"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Chronoscope API Gateway settings.

    All values sourced from environment variables or .env file.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "chronoscope"
    postgres_user: str = "chronoscope"
    postgres_password: str = "changeme"

    @property
    def database_url(self) -> str:
        """Async SQLAlchemy connection string."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    # JWT
    jwt_secret_key: str = "changeme_at_least_32_chars_long_here"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    # CORS
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # App
    environment: str = "development"
    log_level: str = "INFO"

    # Service URLs
    ingestion_url: str = "http://ingestion:8001"
    orchestrator_url: str = "http://agent-orchestrator:8002"
    model_server_url: str = "http://model-server:8003"
    graph_service_url: str = "http://graph-service:8004"
    vector_service_url: str = "http://vector-service:8005"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()


settings: Settings = get_settings()
