"""
SRE RAG Agent — Relational Data Models (SQLAlchemy 2.0)
Defines persistent entities for queries, incident simulations, chaos sessions, and audit events.
"""

import time
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column
from database import Base

try:
    from pgvector.sqlalchemy import Vector
except Exception:  # pragma: no cover - offline fallback when pgvector is absent
    from sqlalchemy import JSON as _FallbackJSON

    def Vector(_dim: int = 384):  # type: ignore[misc]
        return _FallbackJSON()


class QueryHistoryRecord(Base):
    """Stores persistent history of questions and generated RAG answers."""
    __tablename__ = "query_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    top_score: Mapped[float] = mapped_column(Float, default=0.0)
    from_cache: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class IncidentSimulationRecord(Base):
    """Stores completed incident simulation results, MTTD, MTTR, and score."""
    __tablename__ = "incident_simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    scenario_title: Mapped[str] = mapped_column(String(255), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="completed")
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    mttd_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    mttr_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    score: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    commands_executed: Mapped[int] = mapped_column(Integer, default=0)
    operator_solution: Mapped[str] = mapped_column(Text, default="")
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class ChaosSessionRecord(Base):
    """Audit records for Chaos Monkey injection sessions."""
    __tablename__ = "chaos_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    fault_type: Mapped[str] = mapped_column(String(50), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    injected_count: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(50), default="operator")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class ChaosEventRecord(Base):
    """Fine-grained security and operational audit trail of chaos events."""
    __tablename__ = "chaos_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    timestamp: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="operator")
    endpoint: Mapped[str] = mapped_column(String(255), default="")
    client_ip: Mapped[str] = mapped_column(String(50), default="")
    payload: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class DocumentChunkRecord(Base):
    """Persistent knowledge base chunk with technical search tokens and 384-d pgvector embedding."""
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chunk_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String(500), default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    search_tokens: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    embedding: Mapped[Optional[list[float]]] = mapped_column(Vector(384), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class DeploymentChangeRecord(Base):
    """Persistent ArgoCD deployment/sync change history for causal alert correlation."""
    __tablename__ = "deployment_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    project: Mapped[str] = mapped_column(String(100), nullable=False, default="default")
    namespace: Mapped[str] = mapped_column(String(100), nullable=False, default="default", index=True)
    revision: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    previous_revision: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    author: Mapped[str] = mapped_column(String(255), nullable=False, default="argocd")
    commit_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    image_tag: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    sync_status: Mapped[str] = mapped_column(String(50), nullable=False, default="Synced")
    health_status: Mapped[str] = mapped_column(String(50), nullable=False, default="Healthy")
    changed_files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    diff_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    deployed_at: Mapped[float] = mapped_column(Float, nullable=False, default=time.time, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AgentApprovalRecord(Base):
    """Persistent stateful Human-in-the-Loop (HITL) remediation approval records."""
    __tablename__ = "agent_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    approval_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    incident_query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    namespace: Mapped[str] = mapped_column(String(100), nullable=False, default="sre-rag", index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    recommended_command: Mapped[str] = mapped_column(Text, nullable=False, default="")
    root_cause: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parameters_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    suspected_revision: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    previous_revision: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending_approval", index=True)
    requested_by: Mapped[str] = mapped_column(String(255), nullable=False, default="sre-agent")
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    rejected_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    decision_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    execution_result_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# Indexes for telemetry aggregation and dashboard filters
Index("idx_incident_perf", IncidentSimulationRecord.scenario_id, IncidentSimulationRecord.difficulty)
Index("idx_chaos_audit", ChaosEventRecord.event_type, ChaosEventRecord.created_at)
Index("idx_deployment_changes_ns_time", DeploymentChangeRecord.namespace, DeploymentChangeRecord.deployed_at)
Index("idx_agent_approvals_status_created", AgentApprovalRecord.status, AgentApprovalRecord.created_at)
