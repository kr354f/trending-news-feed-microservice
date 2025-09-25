"""Configuration for Trending News Feed Microservice."""
from functools import lru_cache
from pydantic import Field, ConfigDict
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    api_title: str = Field("Trending News Feed Microservice", env="API_TITLE")
    api_version: str = Field("1.0.0", env="API_VERSION")
    api_prefix: str = Field("/api/v1", env="API_PREFIX")
    environment: str = Field("development", env="ENVIRONMENT")
    log_level: str = Field("INFO", env="LOG_LEVEL")
    port: int = Field(8080, env="PORT")
    news_dataset_size: int = Field(120, env="NEWS_DATASET_SIZE")
    news_refresh_interval_seconds: int = Field(300, env="NEWS_REFRESH_INTERVAL_SECONDS")
    cache_ttl_seconds: int = Field(120, env="CACHE_TTL_SECONDS")
    deterministic_seed: int = Field(42, env="NEWS_SEED")
    enable_background_refresh: bool = Field(True, env="ENABLE_BG_REFRESH")
    # Optional external news API aggregation
    enable_external_sources: bool = Field(False, env="ENABLE_EXTERNAL_SOURCES")
    newsapi_key: str | None = Field(None, env="NEWSAPI_KEY")
    guardian_api_key: str | None = Field(None, env="GUARDIAN_API_KEY")
    external_request_timeout: int = Field(5, env="EXTERNAL_REQUEST_TIMEOUT")
    external_max_articles: int = Field(30, env="EXTERNAL_MAX_ARTICLES")

    # Pydantic v2 style configuration
    model_config = ConfigDict(env_file=".env", case_sensitive=False)

    @property
    def is_development(self) -> bool:
        return self.environment.lower() == 'development'

settings = Settings()

@lru_cache()
def get_settings() -> Settings:
    return settings
