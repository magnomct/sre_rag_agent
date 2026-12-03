"""
SRE RAG Agent — Post-Mortem Generator & Continuous Learning Loop (v4.1)
Generates blameless Markdown post-mortems matching docs/postmortem-template.md,
protects disk paths against traversal attacks, and idempotently re-indexes new
post-mortem chunks into the hybrid RAG store (Dense + BM25).
"""

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any

import structlog

from rag.indexer import sre_indexer
from rag.vector_store import hybrid_vector_store

logger = structlog.get_logger()

_FORBIDDEN_PATH_TOKENS = ("..", "/", "\\", "\x00")


def _sanitize_slug(raw: str, fallback: str = "incident") -> str:
    cleaned = re.sub(r"[^a-z0-9-]+", "-", (raw or "").lower()).strip("-")
    return (cleaned[:80].strip("-")) or fallback


def _resolve_postmortem_target(incident_payload: dict[str, Any]) -> tuple[str, str, Path, Path]:
    """Validate explicit filename/slug against path traversal and resolve target path inside docs/postmortems/."""
    explicit_slug = incident_payload.get("slug")
    explicit_filename = incident_payload.get("filename")

    for field_name, raw_val in (("slug", explicit_slug), ("filename", explicit_filename)):
        if raw_val is not None:
            text_val = str(raw_val).strip()
            if text_val and any(tok in text_val for tok in _FORBIDDEN_PATH_TOKENS):
                raise ValueError(
                    f"Invalid postmortem {field_name}: path traversal characters are forbidden."
                )

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if explicit_filename and str(explicit_filename).strip():
        stem = _sanitize_slug(Path(str(explicit_filename).strip()).stem, fallback="")
        if not stem:
            raise ValueError("Invalid postmortem filename.")
        safe_slug = stem
        safe_filename = f"{stem}.md"
    else:
        raw_basis = (
            str(explicit_slug).strip()
            if explicit_slug and str(explicit_slug).strip()
            else str(
                incident_payload.get("scenario_id")
                or incident_payload.get("title")
                or "incident"
            )
        )
        safe_slug = _sanitize_slug(raw_basis, fallback="incident")
        safe_filename = f"{date_str}-{safe_slug}.md"

    postmortems_dir = (Path(sre_indexer.docs_dir) / "postmortems").resolve()
    target_path = (postmortems_dir / safe_filename).resolve()

    if (
        any(tok in safe_filename for tok in _FORBIDDEN_PATH_TOKENS)
        or not target_path.is_relative_to(postmortems_dir)
        or target_path.parent != postmortems_dir
    ):
        raise ValueError("Resolved postmortem path escapes docs/postmortems directory.")

    return safe_slug, safe_filename, postmortems_dir, target_path


def _format_bullets(items: Any, default_lines: list[str]) -> str:
    if isinstance(items, str) and items.strip():
        return items.strip()
    if isinstance(items, (list, tuple)) and items:
        return "\n".join(
            line if str(line).lstrip().startswith("-") else f"- [x] {line}"
            for line in items
            if str(line).strip()
        )
    return "\n".join(default_lines)


def _render_postmortem_markdown(incident_payload: dict[str, Any]) -> str:
    """Render blameless Markdown matching docs/postmortem-template.md sections."""
    now_utc = datetime.now(timezone.utc)
    date_str = now_utc.strftime("%Y-%m-%d")
    time_str = now_utc.strftime("%H:%M")

    title = str(incident_payload.get("title") or "Incidente de Produção").strip()
    scenario_id = str(incident_payload.get("scenario_id") or "incident").strip()
    severity = str(incident_payload.get("severity") or "SEV-2").strip()
    author = str(incident_payload.get("author") or "SRE Autonomous Agent").strip()
    namespace = str(incident_payload.get("namespace") or "sre-rag").strip()
    root_cause = str(incident_payload.get("root_cause") or "Causa raiz sob análise.").strip()
    action_taken = str(incident_payload.get("action_taken") or "Mitigação operacional aplicada.").strip()

    mttr_raw = incident_payload.get("mttr_seconds", 0.0)
    try:
        mttr_seconds = float(mttr_raw or 0.0)
    except (TypeError, ValueError):
        mttr_seconds = 0.0
    duration_label = f"{round(mttr_seconds / 60.0, 2)} minutos ({mttr_seconds:.1f}s)"

    summary = str(incident_payload.get("summary") or "").strip() or (
        f"Durante o incidente '{title}' no namespace `{namespace}` (cenário `{scenario_id}`), "
        f"foi identificada a causa raiz: {root_cause}. A recuperação ocorreu em {mttr_seconds:.1f}s "
        f"após execução da mitigação `{action_taken}`."
    )

    impact = str(incident_payload.get("impact") or "").strip() or (
        f"- **Serviço / Namespace afetado**: `{namespace}` (`{scenario_id}`)\n"
        f"- **Severidade**: {severity}\n"
        f"- **Duração do impacto (MTTR)**: {duration_label}\n"
        f"- **Mitigação aplicada**: `{action_taken}`"
    )

    raw_timeline = incident_payload.get("timeline")
    timeline_rows = []
    if isinstance(raw_timeline, list) and raw_timeline:
        for entry in raw_timeline:
            if isinstance(entry, dict):
                t = str(entry.get("time") or time_str)
                ev = str(entry.get("event") or entry.get("thought") or entry.get("step") or "")
                if ev.strip():
                    timeline_rows.append(f"| {t} | {ev.strip()} |")
    if not timeline_rows:
        timeline_rows = [
            f"| {time_str} | Alerta disparou para `{title}` no namespace `{namespace}`. |",
            f"| {time_str} | Investigação OODA correlacionou sintomas e identificou causa raiz: {root_cause}. |",
            f"| {time_str} | Mitigação aplicada via gate HITL/runbook: `{action_taken}`. |",
            f"| {time_str} | Serviço estabilizado e métricas Golden Signals normalizadas (MTTR {mttr_seconds:.1f}s). |",
        ]
    timeline_block = "\n".join(timeline_rows)

    what_worked_block = _format_bullets(
        incident_payload.get("what_worked"),
        [
            f"- [x] A mitigação `{action_taken}` restaurou a estabilidade do serviço em {mttr_seconds:.1f}s.",
            f"- [x] Correlação causal OODA identificou rapidamente: {root_cause}.",
            "- [x] Salvaguarda Human-in-the-Loop (HITL) validou a segurança da operação antes da execução.",
        ],
    )

    what_went_wrong_block = _format_bullets(
        incident_payload.get("what_went_wrong"),
        [
            f"- [x] Ocorrência do fator causal: {root_cause}.",
            "- [x] Necessidade de validação preventiva adicional no pipeline GitOps antes do sync.",
        ],
    )

    raw_items = incident_payload.get("action_items")
    action_rows = []
    if isinstance(raw_items, list) and raw_items:
        for idx, item in enumerate(raw_items, start=1):
            if isinstance(item, dict):
                act = str(item.get("action") or "").strip()
                owner = str(item.get("owner") or "Equipe SRE")
                prio = str(item.get("priority") or "P1")
                status = str(item.get("status") or "TODO")
                if act:
                    action_rows.append(f"| {idx} | {act} | {owner} | {date_str} | {prio} | {status} |")
            elif str(item).strip():
                action_rows.append(f"| {idx} | {str(item).strip()} | Equipe SRE | {date_str} | P2 | TODO |")
    if not action_rows:
        action_rows = [
            f"| 1 | Adicionar guarda automatizada no CI/ArgoCD para prevenir: {root_cause} | Equipe SRE | {date_str} | P1 | TODO |",
            f"| 2 | Atualizar runbook `{scenario_id}` com a mitigação validada `{action_taken}` | On-Call SRE | {date_str} | P2 | Concluído |",
        ]
    action_items_block = "\n".join(action_rows)

    lessons_learned = str(incident_payload.get("lessons_learned") or "").strip() or (
        f"Para recorrências envolvendo `{scenario_id}` ({root_cause}), aplicar `{action_taken}` "
        "após validação de diff ArgoCD e aprovação operacional."
    )

    return (
        f"# Postmortem: {title}\n\n"
        "## Metadata\n\n"
        "| Campo | Valor |\n"
        "|-------|-------|\n"
        f"| **Data** | {date_str} |\n"
        f"| **Severidade** | {severity} |\n"
        f"| **Duração** | {duration_label} |\n"
        f"| **Autor** | {author} |\n"
        "| **Status** | Final |\n"
        f"| **Cenário** | `{scenario_id}` |\n"
        f"| **Namespace** | `{namespace}` |\n\n"
        "## Resumo\n\n"
        f"{summary}\n\n"
        "## Impacto\n\n"
        f"{impact}\n\n"
        "## Timeline (UTC)\n\n"
        "| Hora | Evento |\n"
        "|------|--------|\n"
        f"{timeline_block}\n\n"
        "## Root Cause (5 Whys)\n\n"
        f"1. **Por que** o serviço foi impactado?\n"
        f"   - Porque {root_cause}.\n"
        f"2. **Por que** a mitigação funcionou?\n"
        f"   - Porque `{action_taken}` reverteu/mitigou a condição anômala em {mttr_seconds:.1f}s.\n\n"
        "## O que deu certo\n\n"
        f"{what_worked_block}\n\n"
        "## O que deu errado\n\n"
        f"{what_went_wrong_block}\n\n"
        "## Action Items\n\n"
        "| # | Ação | Responsável | Prazo | Prioridade | Status |\n"
        "|---|------|-------------|-------|------------|--------|\n"
        f"{action_items_block}\n\n"
        "## Lições Aprendidas\n\n"
        f"> {lessons_learned}\n\n"
        "---\n\n"
        "**⚠️ Postmortems são blameless.** O objetivo é aprender e melhorar, não culpar indivíduos.\n"
    )


def generate_and_index_postmortem(incident_payload: dict[str, Any]) -> dict[str, Any]:
    """
    Generate a blameless Markdown post-mortem from incident telemetry, optionally persist
    safely under docs/postmortems/, and idempotently re-index into sre_indexer & BM25.
    """
    if not isinstance(incident_payload, dict):
        raise ValueError("incident_payload must be a dictionary.")

    title = str(incident_payload.get("title") or "").strip()
    if not title:
        raise ValueError("Postmortem title must not be empty.")

    safe_slug, safe_filename, postmortems_dir, target_path = _resolve_postmortem_target(
        incident_payload
    )
    write_to_disk = bool(incident_payload.get("write_to_disk", False))
    markdown = _render_postmortem_markdown(incident_payload)

    if write_to_disk:
        postmortems_dir.mkdir(parents=True, exist_ok=True)
        target_path.write_text(markdown, encoding="utf-8")

    source_rel = f"docs/postmortems/{safe_filename}"
    new_chunks = sre_indexer.upsert_markdown_document(
        markdown,
        filename=safe_filename,
        category="postmortem",
        source=source_rel,
    )
    bm25_size = hybrid_vector_store.refresh_bm25()

    logger.info(
        "postmortem_generated_and_reindexed",
        filename=safe_filename,
        written_to_disk=write_to_disk,
        reindexed_chunks=len(new_chunks),
        bm25_corpus_size=bm25_size,
    )

    return {
        "status": "generated",
        "title": title,
        "scenario_id": str(incident_payload.get("scenario_id") or safe_slug),
        "slug": safe_slug,
        "filename": safe_filename,
        "source": source_rel,
        "file_path": str(target_path) if write_to_disk else None,
        "written_to_disk": write_to_disk,
        "markdown": markdown,
        "reindexed_chunks": len(new_chunks),
        "chunk_ids": [c.id for c in new_chunks],
        "bm25_corpus_size": bm25_size,
    }
