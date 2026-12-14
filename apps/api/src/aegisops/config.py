"""Centralized configuration and bounded-autonomy policy limits."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AegisOps"
    app_env: Literal["local", "test", "staging", "demo"] = "local"
    demo_mode: bool = True
    log_level: str = "INFO"

    # Persistence
    database_url: str = "sqlite+pysqlite:///./aegisops_local.db"
    checkpoint_database_url: str = ""
    redis_url: str = "memory://"

    # Model & Embedding Providers
    llm_provider: Literal["mock", "openai", "anthropic", "gemini"] = "mock"
    llm_model: str = "mock-deterministic-v1"
    llm_fallback_provider: str = ""
    llm_fallback_model: str = ""
    llm_api_key: str = ""

    embedding_provider: Literal["mock", "openai", "gemini"] = "mock"
    embedding_model: str = "mock-hash-384"
    embedding_api_key: str = ""
    embedding_dimensions: int = Field(default=384, ge=64, le=3072)

    # Safety & Sandbox Guardrails
    production_execution_enabled: bool = False
    github_app_enabled: bool = False
    sandbox_enabled: bool = True
    sandbox_mode: Literal["auto", "docker", "local_allowlist"] = "auto"
    sandbox_network_enabled: bool = False
    sandbox_timeout_seconds: int = Field(default=20, ge=5, le=120)
    sandbox_memory_limit: str = "256m"
    sandbox_cpu_limit: float = Field(default=0.5, gt=0.1, le=2.0)

    # Bounded Graph & Budget Limits
    max_rca_revisions: int = Field(default=2, ge=1, le=5)
    max_investigation_rounds: int = Field(default=2, ge=1, le=5)
    max_remediation_attempts: int = Field(default=2, ge=1, le=5)
    max_patch_attempts: int = Field(default=3, ge=1, le=5)
    max_recovery_attempts: int = Field(default=2, ge=1, le=5)
    incident_wall_clock_seconds: int = Field(default=600, ge=30, le=3600)
    approval_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    max_tool_calls_per_incident: int = Field(default=32, ge=4, le=128)
    max_tokens_per_incident: int = Field(default=50000, ge=1000, le=500000)

    # Auth & Rate Limiting
    api_auth_required: bool = False
    demo_operator_token: str = "demo-operator-local-only"
    rate_limit_per_minute: int = Field(default=60, ge=5, le=1000)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @field_validator("production_execution_enabled")
    @classmethod
    def enforce_no_production_execution_in_demo(cls, v: bool, info: object) -> bool:
        # In AegisOps MVP/demo builds, production mutation must remain disabled.
        if v:
            raise ValueError("PRODUCTION_EXECUTION_ENABLED cannot be true in MVP/demo builds.")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
