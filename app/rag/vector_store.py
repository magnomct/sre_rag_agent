"""
SRE RAG Agent — Advanced Hybrid Vector Store Module (v4.0)
Implements pgvector with HNSW index, BM25 lexical search, Reciprocal Rank Fusion (RRF),
and Cross-Encoder Semantic Re-ranking via FlashRank with resilient fallback.
"""

import json
import math
import os
import tempfile
import threading
import time
import structlog
from typing import List, Dict, Any, Optional
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from config import settings
from rag.indexer import sre_indexer, DocumentChunk
from rag.tokenizer import tokenize_technical

logger = structlog.get_logger()

# Optional FlashRank import
try:
    from flashrank import Ranker, RerankRequest  # type: ignore # pyrefly: ignore[missing-import]
    _HAS_FLASHRANK = True
except Exception:
    _HAS_FLASHRANK = False


class HybridVectorStore:
    """
    Hybrid Search Engine combining Dense Vector Cosine Similarity (pgvector HNSW)
    and Sparse Lexical Matching (BM25) fused via Reciprocal Rank Fusion (RRF, k=60),
    followed by FlashRank cross-encoder re-ranking.
    """

    def __init__(self, rrf_k: int = 60):
        self.rrf_k = rrf_k
        self._bm25_index: Optional[BM25Okapi] = None
        self._bm25_corpus_ids: List[str] = []
        self._bm25_chunk_map: Dict[str, DocumentChunk] = {}
        self._bm25_lock = threading.Lock()
        self._ranker: Optional[Any] = None
        self._pgvector_probe_ttl_seconds: float = 30.0
        self._pgvector_checked_at: Optional[float] = None
        self._pgvector_lock = threading.Lock()
        self._pgvector_available: Optional[bool] = None
        self._init_bm25()
        self._init_ranker()

    @property
    def _pgvector_available(self) -> Optional[bool]:
        return self.__dict__.get("_pgvector_available_val")

    @_pgvector_available.setter
    def _pgvector_available(self, value: Optional[bool]) -> None:
        self.__dict__["_pgvector_available_val"] = value
        self._pgvector_checked_at = None if value is None else time.monotonic()

    def _init_bm25(self):
        """Tokenize document chunks from indexer with technical tokenizer to build BM25 corpus."""
        try:
            chunks = sre_indexer.chunks
            if not chunks:
                self._bm25_index = None
                self._bm25_corpus_ids = []
                self._bm25_chunk_map = {}
                return

            corpus_tokens = []
            new_corpus_ids: List[str] = []
            new_chunk_map: Dict[str, DocumentChunk] = {}
            for chunk in chunks:
                tokens = tokenize_technical(chunk.content)
                corpus_tokens.append(tokens)
                new_corpus_ids.append(chunk.id)
                new_chunk_map[chunk.id] = chunk

            new_bm25 = BM25Okapi(corpus_tokens)
            self._bm25_corpus_ids = new_corpus_ids
            self._bm25_chunk_map = new_chunk_map
            self._bm25_index = new_bm25
            logger.info("bm25_corpus_initialized", total_chunks=len(corpus_tokens))
        except Exception as e:
            logger.warning("bm25_initialization_failed", error=str(e))

    def refresh_bm25(self) -> int:
        """Thread-safely rebuild BM25 index and chunk map from current sre_indexer.chunks."""
        with self._bm25_lock:
            if not sre_indexer._is_indexed and not sre_indexer.chunks:
                sre_indexer.build_index()
            self._init_bm25()
            return len(self._bm25_corpus_ids)

    def _ensure_bm25(self):
        """Thread-safely lazily load sre_indexer and rebuild BM25 if chunks changed or were not loaded."""
        if (
            self._bm25_index is not None
            and sre_indexer.chunks
            and len(self._bm25_corpus_ids) == len(sre_indexer.chunks)
        ):
            return
        with self._bm25_lock:
            if not sre_indexer.chunks:
                sre_indexer.build_index()
            if (
                self._bm25_index is None
                or len(self._bm25_corpus_ids) != len(sre_indexer.chunks)
            ) and sre_indexer.chunks:
                self._init_bm25()

    def _init_ranker(self):
        """Initialize FlashRank cross-encoder model safely across concurrent workers."""
        if _HAS_FLASHRANK:
            lock_path = os.path.join(tempfile.gettempdir(), ".flashrank_init.lock")
            lock_fd = None
            try:
                lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
                try:
                    import fcntl
                    fcntl.flock(lock_fd, fcntl.LOCK_EX)
                except ImportError:
                    pass
                self._ranker = Ranker()
                logger.info("flashrank_ranker_initialized", model="ms-marco-TinyBERT-L-2-v2")
            except Exception as e:
                logger.warning("flashrank_load_failed", error=str(e))
            finally:
                if lock_fd is not None:
                    try:
                        import fcntl
                        fcntl.flock(lock_fd, fcntl.LOCK_UN)
                    except ImportError:
                        pass
                    os.close(lock_fd)
                self._ranker = None

    def _connect_postgres(self):
        """Open a short-timeout psycopg2 connection to PostgreSQL."""
        import psycopg2

        return psycopg2.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            dbname=settings.postgres_db,
            user=settings.postgres_user,
            password=settings.postgres_password,
            connect_timeout=1,
        )

    def _is_negative_probe_fresh(self) -> bool:
        return (
            self._pgvector_available is False
            and self._pgvector_checked_at is not None
            and (time.monotonic() - self._pgvector_checked_at) < self._pgvector_probe_ttl_seconds
        )

    def _probe_pgvector(self) -> bool:
        """
        Probe PostgreSQL for pgvector extension, document_chunks table, and populated embeddings.
        Caches negative results with a short TTL so workers recover without paying an unpooled
        DB connection attempt and empty scan on every query.
        """
        if self._pgvector_available is True:
            return True
        if self._is_negative_probe_fresh():
            return False

        with self._pgvector_lock:
            if self._pgvector_available is True:
                return True
            if self._is_negative_probe_fresh():
                return False

            try:
                conn = self._connect_postgres()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                        if cur.fetchone() is None:
                            self._pgvector_available = False
                            return False
                        cur.execute("SELECT to_regclass('public.document_chunks')")
                        reg_row = cur.fetchone()
                        if not reg_row or reg_row[0] is None:
                            self._pgvector_available = False
                            return False
                        cur.execute(
                            "SELECT EXISTS (SELECT 1 FROM document_chunks "
                            "WHERE embedding IS NOT NULL LIMIT 1)"
                        )
                        has_rows = bool(cur.fetchone()[0])
                        self._pgvector_available = has_rows
                        return has_rows
                finally:
                    conn.close()
            except Exception as exc:
                logger.debug("pgvector_probe_offline_fallback", error=str(exc))
                self._pgvector_available = False
                return False

    def _search_pgvector_sync(
        self, query_embedding: List[float], top_k: int = 20
    ) -> List[Dict[str, Any]]:
        """Execute cosine distance query against PostgreSQL pgvector HNSW index."""
        norm = math.sqrt(sum(x * x for x in query_embedding)) or 1.0
        norm_query = [x / norm for x in query_embedding]
        vec_literal = "[" + ",".join(f"{x:.8f}" for x in norm_query) + "]"

        conn = self._connect_postgres()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT chunk_id, title, source, category, section, content, metadata_json,
                           1 - (embedding <=> %s::vector) AS score
                    FROM document_chunks
                    WHERE embedding IS NOT NULL
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (vec_literal, vec_literal, top_k),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        results = []
        for chunk_id, title, source, category, section, content, metadata_json, score in rows:
            try:
                metadata = json.loads(metadata_json or "{}")
            except Exception:
                metadata = {}
            chunk = DocumentChunk(
                id=chunk_id,
                title=title,
                source=source,
                category=category,
                section=section or "",
                content=content,
                metadata=metadata,
            )
            results.append({
                "chunk": chunk,
                "score": float(score or 0.0),
                "type": "dense_vector",
            })
        return results

    async def sync_chunks_to_pgvector(self, session: Optional[Any] = None) -> int:
        """Persist all indexed chunks and 384-d embeddings into PostgreSQL document_chunks."""
        import database
        from models import DocumentChunkRecord

        if not sre_indexer.chunks:
            sre_indexer.build_index()
        chunks = sre_indexer.chunks
        if not chunks:
            return 0

        async def _upsert(db_session: Any) -> int:
            existing_res = await db_session.execute(select(DocumentChunkRecord))
            existing_map = {
                row.chunk_id: row for row in existing_res.scalars().all()
            }

            for chunk in chunks:
                tokens_str = " ".join(tokenize_technical(chunk.content))
                meta_str = json.dumps(chunk.metadata or {}, ensure_ascii=False)
                if chunk.id in existing_map:
                    rec = existing_map[chunk.id]
                    rec.title = chunk.title
                    rec.source = chunk.source
                    rec.category = chunk.category
                    rec.section = chunk.section
                    rec.content = chunk.content
                    rec.search_tokens = tokens_str
                    rec.metadata_json = meta_str
                    rec.embedding = chunk.embedding
                else:
                    db_session.add(
                        DocumentChunkRecord(
                            chunk_id=chunk.id,
                            title=chunk.title,
                            source=chunk.source,
                            category=chunk.category,
                            section=chunk.section,
                            content=chunk.content,
                            search_tokens=tokens_str,
                            metadata_json=meta_str,
                            embedding=chunk.embedding,
                        )
                    )

            await db_session.commit()
            self._pgvector_available = True
            logger.info("pgvector_chunks_synced", total_chunks=len(chunks))
            return len(chunks)

        try:
            if session is not None:
                return await _upsert(session)
            async with database.AsyncSessionFactory() as db_session:
                return await _upsert(db_session)
        except Exception as exc:
            self._pgvector_available = False
            logger.debug("pgvector_sync_offline_fallback", error=str(exc))
            return 0

    def search_bm25(self, query: str, top_k: int = 20) -> List[Dict[str, Any]]:
        """Perform sparse lexical search using BM25 with technical tokenization."""
        self._ensure_bm25()
        with self._bm25_lock:
            bm25_index = self._bm25_index
            corpus_ids = list(self._bm25_corpus_ids)
            chunk_map = dict(self._bm25_chunk_map)
        if not bm25_index or not corpus_ids:
            return []

        tokens = tokenize_technical(query)
        if not tokens:
            return []

        scores = bm25_index.get_scores(tokens)
        scored_pairs = sorted(
            enumerate(scores), key=lambda x: x[1], reverse=True
        )[:top_k]

        results = []
        for idx, score in scored_pairs:
            if score <= 0.0:
                continue
            chunk_id = corpus_ids[idx]
            chunk = chunk_map.get(chunk_id)
            if chunk:
                results.append({
                    "chunk": chunk,
                    "score": float(score),
                    "type": "sparse_bm25",
                })
        return results

    def search_dense(self, query_embedding: List[float], top_k: int = 20) -> List[Dict[str, Any]]:
        """
        Perform dense semantic search. Queries pgvector HNSW when available and populated,
        falling back silently to in-memory sre_indexer.search().
        """
        if self._probe_pgvector():
            try:
                pg_results = self._search_pgvector_sync(query_embedding, top_k=top_k)
                if pg_results:
                    return pg_results
                self._pgvector_available = False
            except Exception as exc:
                logger.debug("pgvector_search_fallback_to_json", error=str(exc))
                self._pgvector_available = False

        raw_results = sre_indexer.search(query_embedding, top_k=top_k)
        results = []
        chunk_dict = {c.id: c for c in sre_indexer.chunks}
        for item in raw_results:
            cid = item.get("id")
            chunk = chunk_dict.get(cid)
            if not chunk:
                chunk = DocumentChunk(
                    id=item.get("id", ""),
                    title=item.get("title", ""),
                    content=item.get("content", ""),
                    source=item.get("source", ""),
                    category=item.get("category", ""),
                    section=item.get("section", ""),
                    metadata=item.get("metadata", {}),
                )
            results.append({
                "chunk": chunk,
                "score": float(item["score"]),
                "type": "dense_vector",
            })
        return results

    def fuse_rrf(
        self,
        dense_results: List[Dict[str, Any]],
        sparse_results: List[Dict[str, Any]],
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Reciprocal Rank Fusion (RRF) algorithm:
        RRF_Score(d) = sum(1 / (k + rank_m(d))) for each retrieval modality m.
        """
        rrf_scores: Dict[str, float] = {}
        chunk_map: Dict[str, DocumentChunk] = {}

        # 1. Score dense rankings
        for rank, item in enumerate(dense_results):
            cid = item["chunk"].id
            chunk_map[cid] = item["chunk"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (self.rrf_k + (rank + 1)))

        # 2. Score sparse rankings
        for rank, item in enumerate(sparse_results):
            cid = item["chunk"].id
            chunk_map[cid] = item["chunk"]
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (self.rrf_k + (rank + 1)))

        # 3. Sort by aggregated RRF score
        sorted_cids = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        fused = []
        for cid, score in sorted_cids:
            fused.append({
                "chunk": chunk_map[cid],
                "score": score,
                "rrf_score": score,
            })
        return fused

    def rerank_flashrank(
        self, query: str, candidate_chunks: List[Dict[str, Any]], top_n: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Re-score top candidates using FlashRank cross-encoder.
        Falls back to raw RRF order if FlashRank is unavailable.
        """
        if not self._ranker or not candidate_chunks:
            return candidate_chunks[:top_n]

        try:
            passages = [
                {
                    "id": i,
                    "text": item["chunk"].content,
                    "meta": {"chunk_id": item["chunk"].id, "item": item},
                }
                for i, item in enumerate(candidate_chunks)
            ]

            rerank_request = RerankRequest(query=query, passages=passages)
            results = self._ranker.rerank(rerank_request)

            reranked = []
            for r in results[:top_n]:
                original_item = r["meta"]["item"]
                original_item["cross_score"] = float(r["score"])
                reranked.append(original_item)

            logger.info("flashrank_rerank_completed", candidates_evaluated=len(candidate_chunks), selected=len(reranked))
            return reranked
        except Exception as e:
            logger.warning("flashrank_rerank_fallback", error=str(e))
            return candidate_chunks[:top_n]

    def hybrid_search(
        self, query: str, query_embedding: List[float], top_k: int = 10, top_n: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Complete 3-stage hybrid search pipeline:
        Stage 1: Retrieve Dense candidates (cosine) + Sparse candidates (BM25)
        Stage 2: Fuse via Reciprocal Rank Fusion (RRF, k=60)
        Stage 3: Cross-encoder semantic re-ranking with FlashRank
        """
        dense_candidates = self.search_dense(query_embedding, top_k=top_k * 2)
        sparse_candidates = self.search_bm25(query, top_k=top_k * 2)

        fused_candidates = self.fuse_rrf(dense_candidates, sparse_candidates, top_k=top_k)
        final_results = self.rerank_flashrank(query, fused_candidates, top_n=top_n)

        return final_results

    def _fill_category_shortfall(
        self,
        query: str,
        existing: List[Dict[str, Any]],
        dense_candidates: List[Dict[str, Any]],
        sparse_candidates: List[Dict[str, Any]],
        category: str,
        target_count: int,
    ) -> List[Dict[str, Any]]:
        """Fallback category-specific RRF+FlashRank pass if top-15 pool lacks enough matches."""
        if target_count <= 0 or len(existing) >= target_count:
            return existing[:target_count]

        seen_ids = {item["chunk"].id for item in existing}
        cat_dense = [c for c in dense_candidates if c["chunk"].category == category]
        cat_sparse = [c for c in sparse_candidates if c["chunk"].category == category]
        fused_cat = self.fuse_rrf(cat_dense, cat_sparse, top_k=max(target_count * 3, 10))
        reranked_cat = self.rerank_flashrank(query, fused_cat, top_n=len(fused_cat))

        filled = list(existing)
        for item in reranked_cat:
            if item["chunk"].id not in seen_ids:
                seen_ids.add(item["chunk"].id)
                filled.append(item)
                if len(filled) >= target_count:
                    break
        return filled[:target_count]

    def hybrid_search_stratified(
        self,
        query: str,
        query_embedding: List[float],
        top_runbooks: int = 3,
        top_postmortems: int = 2,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Stratified 3-stage hybrid search returning Runbooks and Historical Post-Mortems
        in separate buckets so operational guides never crowd out post-mortem lessons.
        """
        pool_k = max(15, top_runbooks + top_postmortems)
        dense_candidates = self.search_dense(query_embedding, top_k=max(pool_k * 2, 40))
        sparse_candidates = self.search_bm25(query, top_k=max(pool_k * 2, 40))

        fused_candidates = self.fuse_rrf(dense_candidates, sparse_candidates, top_k=pool_k)
        reranked = self.rerank_flashrank(query, fused_candidates, top_n=len(fused_candidates))

        runbooks = [r for r in reranked if r["chunk"].category == "runbook"][:top_runbooks]
        postmortems = [r for r in reranked if r["chunk"].category == "postmortem"][:top_postmortems]

        runbooks = self._fill_category_shortfall(
            query, runbooks, dense_candidates, sparse_candidates, "runbook", top_runbooks
        )
        postmortems = self._fill_category_shortfall(
            query, postmortems, dense_candidates, sparse_candidates, "postmortem", top_postmortems
        )

        return {"runbooks": runbooks, "postmortems": postmortems}


# Global singleton vector store
hybrid_vector_store = HybridVectorStore()
