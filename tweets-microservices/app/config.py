"""Configuration management using environment variables and Pydantic settings."""

import os
from typing import Optional, List
from pydantic import BaseSettings, Field, validator
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Twitter API Configuration
    twitter_api_key: str = Field(..., env="TWITTER_API_KEY")
    twitter_api_secret: str = Field(..., env="TWITTER_API_SECRET")
    twitter_access_token: str = Field(..., env="TWITTER_ACCESS_TOKEN")
    twitter_access_token_secret: str = Field(..., env="TWITTER_ACCESS_TOKEN_SECRET")
    twitter_bearer_token: Optional[str] = Field(None, env="TWITTER_BEARER_TOKEN")
    
    # Redis Configuration
    redis_url: str = Field("redis://localhost:6379/0", env="REDIS_URL")
    redis_password: Optional[str] = Field(None, env="REDIS_PASSWORD")
    redis_ssl: bool = Field(False, env="REDIS_SSL")
    
    # API Configuration
    api_key: Optional[str] = Field(None, env="API_KEY")
    api_title: str = Field("Trending Tweets Microservice", env="API_TITLE")
    api_version: str = Field("1.0.0", env="API_VERSION")
    api_prefix: str = Field("/api/v1", env="API_PREFIX")
    
    # Application Configuration
    debug: bool = Field(False, env="DEBUG")
    log_level: str = Field("INFO", env="LOG_LEVEL")
    environment: str = Field("production", env="ENVIRONMENT")
    
    # Server Configuration
    host: str = Field("0.0.0.0", env="HOST")
    port: int = Field(8000, env="PORT")
    workers: int = Field(1, env="WORKERS")
    
    # Cache Configuration
    cache_expire_seconds: int = Field(300, env="CACHE_EXPIRE_SECONDS")
    trending_cache_expire: int = Field(600, env="TRENDING_CACHE_EXPIRE")
    search_cache_expire: int = Field(180, env="SEARCH_CACHE_EXPIRE")
    
    # Rate Limiting Configuration
    twitter_rate_limit_window: int = Field(900, env="TWITTER_RATE_LIMIT_WINDOW")  # 15 minutes
    twitter_rate_limit_requests: int = Field(450, env="TWITTER_RATE_LIMIT_REQUESTS")
    api_rate_limit_per_minute: int = Field(60, env="API_RATE_LIMIT_PER_MINUTE")
    
    # Telecom Configuration
    telecom_boost_multiplier: float = Field(1.5, env="TELECOM_BOOST_MULTIPLIER")
    telecom_keywords: List[str] = Field(
        default=[
            "5G", "Nokia", "eMBB", "URLLC", "mMTC", "RAN", "core network",
            "network slicing", "edge computing", "IoT", "private network",
            "spectrum", "baseband", "antenna", "cell tower", "LTE", "4G",
            "telecommunications", "wireless", "mobile network", "carrier",
            "operator", "infrastructure", "broadband", "fiber", "backhaul"
        ],
        env="TELECOM_KEYWORDS"
    )
    
    # Security Configuration
    cors_origins: List[str] = Field(["*"], env="CORS_ORIGINS")
    allowed_hosts: List[str] = Field(["*"], env="ALLOWED_HOSTS")
    
    # Monitoring Configuration
    enable_metrics: bool = Field(True, env="ENABLE_METRICS")
    metrics_path: str = Field("/api/v1/metrics", env="METRICS_PATH")
    health_check_path: str = Field("/api/v1/health", env="HEALTH_CHECK_PATH")
    
    # Background Tasks Configuration
    enable_background_cache_warming: bool = Field(True, env="ENABLE_BACKGROUND_CACHE_WARMING")
    cache_warming_interval_minutes: int = Field(10, env="CACHE_WARMING_INTERVAL_MINUTES")
    
    # Retry Configuration
    max_retries: int = Field(3, env="MAX_RETRIES")
    retry_delay_seconds: float = Field(1.0, env="RETRY_DELAY_SECONDS")
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Validate log level is one of the standard levels."""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'Log level must be one of: {valid_levels}')
        return v.upper()
    
    @validator('environment')
    def validate_environment(cls, v):
        """Validate environment is one of the expected values."""
        valid_envs = ['development', 'staging', 'production', 'testing']
        if v.lower() not in valid_envs:
            raise ValueError(f'Environment must be one of: {valid_envs}')
        return v.lower()
    
    @validator('telecom_boost_multiplier')
    def validate_boost_multiplier(cls, v):
        """Ensure boost multiplier is reasonable."""
        if not 1.0 <= v <= 5.0:
            raise ValueError('Telecom boost multiplier must be between 1.0 and 5.0')
        return v
    
    @validator('telecom_keywords')
    def validate_telecom_keywords(cls, v):
        """Ensure telecom keywords are properly formatted."""
        if isinstance(v, str):
            # Handle comma-separated string from environment
            v = [kw.strip() for kw in v.split(',') if kw.strip()]
        return [kw.lower() for kw in v if kw.strip()]
    
    @validator('cors_origins')
    def validate_cors_origins(cls, v):
        """Handle CORS origins from environment variable."""
        if isinstance(v, str):
            v = [origin.strip() for origin in v.split(',') if origin.strip()]
        return v
    
    @validator('allowed_hosts')
    def validate_allowed_hosts(cls, v):
        """Handle allowed hosts from environment variable."""
        if isinstance(v, str):
            v = [host.strip() for host in v.split(',') if host.strip()]
        return v
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.environment == 'development'
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.environment == 'production'
    
    @property
    def redis_config(self) -> dict:
        """Get Redis connection configuration."""
        config = {
            'url': self.redis_url,
            'decode_responses': True,
            'retry_on_timeout': True,
            'socket_keepalive': True,
            'socket_keepalive_options': {},
        }
        
        if self.redis_password:
            config['password'] = self.redis_password
        
        if self.redis_ssl:
            config['ssl_cert_reqs'] = None
        
        return config
    
    @property
    def twitter_config(self) -> dict:
        """Get Twitter API configuration."""
        return {
            'api_key': self.twitter_api_key,
            'api_secret': self.twitter_api_secret,
            'access_token': self.twitter_access_token,
            'access_token_secret': self.twitter_access_token_secret,
            'bearer_token': self.twitter_bearer_token,
        }
    
    class Config:
        """Pydantic configuration."""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        validate_assignment = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()


def load_settings_from_file(file_path: str) -> Settings:
    """Load settings from a specific file path."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Settings file not found: {file_path}")
    
    return Settings(_env_file=file_path)


# Export commonly used settings
settings = get_settings()
