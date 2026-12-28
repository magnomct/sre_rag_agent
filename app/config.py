"""
SRE RAG Agent — Configuration Module
Loads settings from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="sre-rag-api", description="Application name")
    app_version: str = Field(default="5.0.1", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    environment: str = Field(
        default="development",
        description="Deployment environment: development, staging, or production",
    )
    enable_docs: bool = Field(
        default=True,
        description="Enable Swagger/OpenAPI docs (auto-disabled in production)",
    )
    log_level: str = Field(default="INFO", description="Log level")
    log_format: str = Field(default="json", description="Log format: json or console")
    require_human_approval: bool = Field(
        default=True,
        description="Enforce Human-in-the-Loop approval gate before executing automated remediations",
    )

    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8080, description="Server port")
    workers: int = Field(default=2, description="Number of workers")

    # PostgreSQL
    postgres_host: str = Field(default="postgresql", description="PostgreSQL host")
    postgres_port: int = Field(default=5432, description="PostgreSQL port")
    postgres_db: str = Field(default="sre_rag", description="PostgreSQL database")
    postgres_user: str = Field(default="sre_user", description="PostgreSQL user")
    postgres_password: str = Field(
        default="",
        description="PostgreSQL password — MUST be set via POSTGRES_PASSWORD env var in production",
    )
    postgres_pool_size: int = Field(default=10, description="PostgreSQL async connection pool size")
    postgres_max_overflow: int = Field(default=20, description="PostgreSQL async connection max overflow")

    # Redis
    redis_host: str = Field(default="redis", description="Redis host")
    redis_port: int = Field(default=6379, description="Redis port")
    redis_db: int = Field(default=0, description="Redis database number")
    redis_password: str = Field(default="", description="Redis password")
    redis_max_connections: int = Field(
        default=16,
        ge=1,
        description="Maximum connections per worker in the Redis client connection pool",
    )
    redis_cooldown_seconds: int = Field(
        default=30,
        ge=1,
        description="Circuit-breaker cooldown in seconds before retrying Redis after a connection failure",
    )

    # RAG
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Sentence transformer model for embeddings",
    )
    chunk_size: int = Field(default=512, description="Document chunk size")
    chunk_overlap: int = Field(default=50, description="Chunk overlap size")
    top_k: int = Field(default=5, description="Number of top results to retrieve")

    # ArgoCD Change Correlation (v4.1)
    argocd_server_url: str = Field(
        default="",
        description="Optional ArgoCD API base URL for live application polling",
    )
    argocd_api_token: str = Field(
        default="",
        description="Optional ArgoCD API Bearer token",
    )
    argocd_webhook_secret: str = Field(
        default="",
        description="Shared HMAC-SHA256 secret for ArgoCD webhook signature verification",
    )
    argocd_correlation_window_minutes: int = Field(
        default=30,
        description="Lookback window in minutes for alert-to-deployment correlation",
    )

    # Alertmanager Closed-Loop Webhook (v5.0)
    alertmanager_webhook_token: str = Field(
        default="",
        description="Optional Bearer token required on /api/v1/webhooks/alertmanager",
    )
    alert_dedup_ttl_seconds: int = Field(
        default=300,
        ge=1,
        description="Deduplication TTL in seconds for firing Alertmanager fingerprints",
    )

    # Pluggable LLM Reasoning Adapter (v5.0)
    llm_provider: str = Field(
        default="deterministic",
        description="Reasoning provider: deterministic, ollama, or openai_compat",
    )
    llm_base_url: str = Field(
        default="http://localhost:11434",
        description="Base URL for Ollama or OpenAI-compatible LLM endpoint",
    )
    llm_model: str = Field(
        default="llama3.1:8b",
        description="LLM model identifier used when llm_provider is enabled",
    )
    llm_api_key: str = Field(
        default="",
        description="Optional API key for OpenAI-compatible LLM providers",
    )
    llm_timeout_seconds: float = Field(
        default=8.0,
        gt=0.0,
        description="Timeout in seconds for external LLM synthesis before deterministic fallback",
    )

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def async_postgres_url(self) -> str:
        auth = f"{self.postgres_user}:{self.postgres_password}@" if self.postgres_password else ""
        return f"postgresql+asyncpg://{auth}{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def docs_url(self) -> str | None:
        if self.is_production or not self.enable_docs:
            return None
        return "/docs"

    @property
    def openapi_url(self) -> str | None:
        if self.is_production or not self.enable_docs:
            return None
        return "/openapi.json"

    @property
    def redoc_url(self) -> str | None:
        if self.is_production or not self.enable_docs:
            return None
        return "/redoc"

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


settings = Settings()
