"""Pydantic models for news microservice."""
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from enum import Enum

class Region(str, Enum):
    GLOBAL = "Global"
    NA = "North America"
    EU = "Europe"
    APAC = "APAC"
    LATAM = "LATAM"
    MEA = "Middle East & Africa"

class Article(BaseModel):
    id: str
    title: str
    summary: str
    content: str
    category: str
    region: str
    source: str
    author: str
    published_at: datetime
    trending_score: float = Field(ge=0, le=1)
    keywords: List[str] = []

class ArticleListResponse(BaseModel):
    articles: List[Article]
    total: int
    limit: int
    offset: int
    cached: bool = False

class SingleArticleResponse(BaseModel):
    article: Article

class MetaResponse(BaseModel):
    categories: List[str]
    regions: List[str]
    sources: List[str]
    total_articles: int

class TrendingArticlesResponse(BaseModel):
    articles: List[Article]
    # Use timezone-aware UTC timestamp (utcnow deprecated in newer Python versions)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    cache_status: str

class HealthResponse(BaseModel):
    status: str
    uptime_seconds: float
    version: str
    dataset_size: int

class MetricsResponse(BaseModel):
    requests_total: int
    average_latency_ms: float
    cache_hit_rate: float
    articles_served: int

class ErrorResponse(BaseModel):
    error: str
    message: str
    correlation_id: str
    # Timezone-aware UTC timestamp
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    details: Optional[Dict[str, Any]] = None
