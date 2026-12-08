"""
Unit and Integration Tests for Technical SRE Tokenizer, Persistent pgvector Store,
and Stratified Runbook + Post-Mortem Retrieval (v4.1 Task 1).
"""

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
import pytest
from unittest.mock import AsyncMock, MagicMock

from rag.tokenizer import tokenize_technical
from rag.vector_store import hybrid_vector_store
from rag.embeddings import generate_query_embedding
from agent.tools import search_knowledge, search_runbooks
from models import DocumentChunkRecord
import database


def test_technical_tokenizer_preserves_exit_codes_pods_and_hashes():
    tokens = tokenize_technical(
        "Pod api-deployment-7f89d crashed with (OOMKilled) exit_code=137 sha256:9f86d08!"
    )
    assert "api-deployment-7f89d" in tokens
    assert "oomkilled" in tokens
    assert "137" in tokens
    assert "exit_code" in tokens
    assert "9f86d08" in tokens
    # Sub-tokens preserved and deduplicated in order
    assert "exit" in tokens
    assert "code" in tokens
    assert len(tokens) == len(set(tokens))


def test_technical_tokenizer_handles_empty_and_punctuation():
    assert tokenize_technical("") == []
    assert tokenize_technical("   ... --- !!!   ") == []
    tokens = tokenize_technical("KeyError: 'DATABASE_URL' [docs/runbooks/oom-kill.md]")
    assert "keyerror" in tokens
    assert "database_url" in tokens
    assert "database" in tokens
    assert "url" in tokens
    assert "docs/runbooks/oom-kill.md" in tokens


def test_bm25_matches_exact_technical_tokens():
    results = hybrid_vector_store.search_bm25("exit_code=137 KeyError DATABASE_URL", top_k=5)
    assert len(results) > 0


def test_stratified_search_returns_postmortems_and_runbooks_separately():
    query = "Redis ERR max number of clients reached connection pool"
    emb = generate_query_embedding(query)
    res = hybrid_vector_store.hybrid_search_stratified(
        query, emb, top_runbooks=2, top_postmortems=2
    )
    assert "runbooks" in res and "postmortems" in res
    assert len(res["runbooks"]) >= 1
    assert len(res["postmortems"]) >= 1
    assert all(item["chunk"].category == "runbook" for item in res["runbooks"])
    assert res["postmortems"][0]["chunk"].category == "postmortem"
    assert all(item["chunk"].category == "postmortem" for item in res["postmortems"])


@pytest.mark.asyncio
async def test_search_knowledge_and_offline_pgvector_fallback(monkeypatch):
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", False)
    out = await search_knowledge(
        "CrashLoopBackOff KeyError DATABASE_URL", top_runbooks=2, top_postmortems=1
    )
    assert out["runbooks"]
    assert out["postmortems"]
    assert "what_worked_last_time" in out["postmortems"][0]
    assert isinstance(out["postmortems"][0]["what_worked_last_time"], str)
    assert len(out["postmortems"][0]["what_worked_last_time"].strip()) > 0


@pytest.mark.asyncio
async def test_search_runbooks_backward_compatibility(monkeypatch):
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", False)
    out = await search_runbooks("CrashLoopBackOff container exit code 137", top_k=2)
    assert out["query"] == "CrashLoopBackOff container exit code 137"
    assert out["total_found"] >= 1
    assert len(out["results"]) >= 1
    first = out["results"][0]
    assert {"title", "source", "category", "score", "content_preview"}.issubset(first.keys())


def test_document_chunk_record_schema_columns():
    cols = set(DocumentChunkRecord.__table__.columns.keys())
    expected = {
        "id",
        "chunk_id",
        "title",
        "source",
        "category",
        "section",
        "content",
        "search_tokens",
        "metadata_json",
        "embedding",
        "updated_at",
    }
    assert expected.issubset(cols)
    assert DocumentChunkRecord.__tablename__ == "document_chunks"


@pytest.mark.asyncio
async def test_init_db_survives_missing_pgvector_extension(monkeypatch):
    """Verify init_db guards CREATE EXTENSION IF NOT EXISTS vector cleanly on plain Postgres."""
    executed_sql: list[str] = []

    class FakeConn:
        async def execute(self, stmt, *args, **kwargs):
            sql = str(stmt)
            executed_sql.append(sql)
            if "CREATE EXTENSION" in sql:
                raise RuntimeError("extension vector is not available")

        async def run_sync(self, fn):
            # Simulate schema sync succeeding for non-vector tables
            return None

    class FakeBeginCtx:
        async def __aenter__(self):
            return FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    fake_engine = MagicMock()
    fake_engine.begin.side_effect = lambda: FakeBeginCtx()
    monkeypatch.setattr(database, "engine", fake_engine)

    ok = await database.init_db()
    assert ok is True
    assert any("CREATE EXTENSION IF NOT EXISTS vector" in s for s in executed_sql)


@pytest.mark.asyncio
async def test_sync_chunks_to_pgvector_offline_returns_zero(monkeypatch):
    class FailingFactory:
        def __call__(self):
            raise ConnectionRefusedError("Postgres offline")

    monkeypatch.setattr(database, "AsyncSessionFactory", FailingFactory())
    count = await hybrid_vector_store.sync_chunks_to_pgvector()
    assert count == 0
    assert hybrid_vector_store._pgvector_available is False


@pytest.mark.asyncio
async def test_sync_chunks_to_pgvector_upserts_records_with_tokens(monkeypatch):
    added_records = []

    class FakeResult:
        def scalars(self):
            return self

        def all(self):
            return []

    fake_session = AsyncMock()
    fake_session.execute = AsyncMock(return_value=FakeResult())
    fake_session.add = MagicMock(side_effect=lambda rec: added_records.append(rec))
    fake_session.commit = AsyncMock()

    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", None)
    count = await hybrid_vector_store.sync_chunks_to_pgvector(session=fake_session)

    assert count > 100
    assert len(added_records) == count
    assert hybrid_vector_store._pgvector_available is True
    sample = added_records[0]
    assert isinstance(sample, DocumentChunkRecord)
    assert sample.chunk_id
    assert len(sample.search_tokens) > 0
    assert sample.embedding is not None


def test_search_dense_pgvector_path_and_fallback(monkeypatch):
    from rag.indexer import sre_indexer

    sre_indexer.build_index()
    sample_chunk = sre_indexer.chunks[0]

    # 1. Verify pgvector path returns DocumentChunk results when available
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", True)
    monkeypatch.setattr(
        hybrid_vector_store,
        "_search_pgvector_sync",
        lambda emb, top_k=20: [
            {
                "chunk": sample_chunk,
                "score": 0.91,
                "type": "dense_vector",
            }
        ],
    )
    emb = generate_query_embedding("CrashLoopBackOff")
    pg_res = hybrid_vector_store.search_dense(emb, top_k=2)
    assert len(pg_res) == 1
    assert pg_res[0]["score"] == 0.91

    # 2. Verify silent fallback to sre_indexer when pgvector query raises
    def _boom(_emb, top_k=20):
        raise RuntimeError("pgvector connection dropped")

    monkeypatch.setattr(hybrid_vector_store, "_search_pgvector_sync", _boom)
    fallback_res = hybrid_vector_store.search_dense(emb, top_k=2)
    assert len(fallback_res) >= 1
    assert hybrid_vector_store._pgvector_available is False


@pytest.mark.asyncio
async def test_search_knowledge_offloads_stratified_search_to_thread(monkeypatch):
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", False)
    loop_thread_id = threading.get_ident()
    observed_threads: list[int] = []

    original = hybrid_vector_store.hybrid_search_stratified

    def _wrapped(*args, **kwargs):
        observed_threads.append(threading.get_ident())
        return original(*args, **kwargs)

    monkeypatch.setattr(hybrid_vector_store, "hybrid_search_stratified", _wrapped)
    out = await search_knowledge("CrashLoopBackOff KeyError DATABASE_URL", top_runbooks=2, top_postmortems=1)

    assert out["runbooks"]
    assert out["postmortems"]
    assert len(observed_threads) == 1
    assert observed_threads[0] != loop_thread_id


def test_ensure_bm25_thread_safety(monkeypatch):
    assert hasattr(hybrid_vector_store, "_bm25_lock")
    init_calls = 0
    original_init = hybrid_vector_store._init_bm25

    def _counted_init():
        nonlocal init_calls
        init_calls += 1
        return original_init()

    monkeypatch.setattr(hybrid_vector_store, "_init_bm25", _counted_init)
    monkeypatch.setattr(hybrid_vector_store, "_bm25_index", None)

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [
            pool.submit(hybrid_vector_store.search_bm25, "OOMKilled exit_code=137", 3)
            for _ in range(6)
        ]
        all_results = [f.result() for f in futures]

    assert init_calls == 1
    assert all(len(res) > 0 for res in all_results)


def test_pgvector_probe_ttl_recovery_and_empty_table_guard(monkeypatch):
    connect_calls = 0
    state = {"has_ext": True, "regclass": "document_chunks", "has_rows": False}

    class FakeCursor:
        def __init__(self):
            self._last_result = None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            if "pg_extension" in sql:
                self._last_result = (1,) if state["has_ext"] else None
            elif "to_regclass" in sql:
                self._last_result = (state["regclass"],)
            elif "FROM document_chunks" in sql and "EXISTS" in sql:
                self._last_result = (state["has_rows"],)
            else:
                self._last_result = None

        def fetchone(self):
            return self._last_result

    class FakeConn:
        def cursor(self):
            return FakeCursor()

        def close(self):
            pass

    def _fake_connect():
        nonlocal connect_calls
        connect_calls += 1
        return FakeConn()

    monkeypatch.setattr(hybrid_vector_store, "_connect_postgres", _fake_connect)
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", None)

    # 1. Empty document_chunks table -> probes once, caches False for TTL
    assert hybrid_vector_store._probe_pgvector() is False
    assert hybrid_vector_store._pgvector_available is False
    assert connect_calls == 1

    # 2. Within TTL -> cached False without reconnecting
    assert hybrid_vector_store._probe_pgvector() is False
    assert connect_calls == 1

    # 3. Expire TTL and populate table -> recovers automatically to True
    hybrid_vector_store._pgvector_checked_at -= hybrid_vector_store._pgvector_probe_ttl_seconds + 1.0
    state["has_rows"] = True
    assert hybrid_vector_store._probe_pgvector() is True
    assert hybrid_vector_store._pgvector_available is True
    assert connect_calls == 2

    # 4. Missing table via to_regclass -> returns False
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", None)
    state["regclass"] = None
    assert hybrid_vector_store._probe_pgvector() is False
    assert hybrid_vector_store._pgvector_available is False
    assert connect_calls == 3

    # 5. Explicit monkeypatch to False after expired TTL refreshes TTL & skips DB connect
    hybrid_vector_store._pgvector_checked_at -= hybrid_vector_store._pgvector_probe_ttl_seconds + 1.0
    monkeypatch.setattr(hybrid_vector_store, "_pgvector_available", False)
    assert hybrid_vector_store._probe_pgvector() is False
    assert connect_calls == 3


@pytest.mark.asyncio
async def test_init_db_acquires_pg_advisory_lock_on_postgresql(monkeypatch):
    """Verify init_db serializes multi-worker DDL with pg_advisory_xact_lock on PostgreSQL."""
    executed_sql: list[str] = []

    class FakeConn:
        async def execute(self, stmt, *args, **kwargs):
            executed_sql.append(str(stmt))

        async def run_sync(self, fn):
            return None

    class FakeBeginCtx:
        async def __aenter__(self):
            return FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    fake_engine = MagicMock()
    fake_engine.dialect.name = "postgresql"
    fake_engine.begin.side_effect = lambda: FakeBeginCtx()
    monkeypatch.setattr(database, "engine", fake_engine)

    ok = await database.init_db()
    assert ok is True
    advisory_calls = [s for s in executed_sql if "pg_advisory_xact_lock" in s]
    assert len(advisory_calls) == 2
    assert any("CREATE EXTENSION IF NOT EXISTS vector" in s for s in executed_sql)
