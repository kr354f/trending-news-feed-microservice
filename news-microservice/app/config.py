"""Configuration for Trending News Feed Microservice."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    api_title: str = "Trending News Feed Microservice"
    api_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    environment: str = "development"
    log_level: str = "INFO"
    port: int = 8080
    news_dataset_size: int = 120
    news_refresh_interval_seconds: int = 300
    cache_ttl_seconds: int = 120
    deterministic_seed: int = 42
    enable_background_refresh: bool = True
    # Optional external news API aggregation
    enable_external_sources: bool = False
    newsapi_key: str | None = None
    guardian_api_key: str | None = None
    external_request_timeout: int = 5
    external_max_articles: int = 30

    # Pydantic v2 style configuration
    # extra="ignore" ensures unrelated environment variables (e.g. PYTHONPATH from .env) do not raise ValidationError during test collection
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def is_development(self) -> bool:
        return self.environment.lower() == 'development'

settings = Settings()

@lru_cache()
def get_settings() -> Settings:
    return settings
