"""Pydantic models for request/response validation and data structures."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator, constr
from enum import Enum


class LanguageCode(str, Enum):
    """Supported language codes for tweet filtering."""
    ENGLISH = "en"
    SPANISH = "es"
    FRENCH = "fr"
    GERMAN = "de"
    ITALIAN = "it"
    PORTUGUESE = "pt"
    JAPANESE = "ja"
    KOREAN = "ko"
    CHINESE = "zh"


class HashtagSearchRequest(BaseModel):
    """Request model for hashtag-based tweet search."""
    hashtags: List[constr(min_length=1, max_length=100)] = Field(
        ..., 
        description="List of hashtags to search for",
        example=["#5G", "#Nokia"]
    )
    language: Optional[LanguageCode] = Field(
        default=LanguageCode.ENGLISH,
        description="Language filter for tweets"
    )
    max_results: Optional[int] = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of tweets to return"
    )

    @validator('hashtags')
    def validate_hashtags(cls, v):
        """Ensure hashtags start with # and are properly formatted."""
        validated = []
        for tag in v:
            if not tag.startswith('#'):
                tag = f"#{tag}"
            validated.append(tag)
        return validated


class TopicSearchRequest(BaseModel):
    """Request model for topic-based tweet search."""
    keywords: List[constr(min_length=1, max_length=100)] = Field(
        ..., 
        description="List of keywords/topics to search for",
        example=["5G technology", "Nokia networks"]
    )
    language: Optional[LanguageCode] = Field(
        default=LanguageCode.ENGLISH,
        description="Language filter for tweets"
    )
    max_results: Optional[int] = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of tweets to return"
    )


class TweetData(BaseModel):
    """Model representing a single tweet."""
    id: str = Field(..., description="Unique tweet identifier")
    text: str = Field(..., description="Tweet content")
    author: str = Field(..., description="Tweet author username")
    created_at: datetime = Field(..., description="Tweet creation timestamp")
    engagement_score: float = Field(
        ..., 
        ge=0.0, 
        le=1.0, 
        description="Engagement score (0.0-1.0)"
    )
    retweet_count: int = Field(default=0, ge=0)
    like_count: int = Field(default=0, ge=0)
    reply_count: int = Field(default=0, ge=0)
    is_telecom_related: bool = Field(default=False, description="Whether tweet contains telecom keywords")
    telecom_keywords: List[str] = Field(default_factory=list, description="Detected telecom keywords")


class TweetSearchResponse(BaseModel):
    """Response model for tweet search operations."""
    tweets: List[TweetData] = Field(..., description="List of retrieved tweets")
    cached: bool = Field(..., description="Whether results were served from cache")
    total_count: int = Field(..., ge=0, description="Total number of tweets found")
    search_metadata: Dict[str, Any] = Field(default_factory=dict)


class TrendingTopic(BaseModel):
    """Model representing a trending topic."""
    topic: str = Field(..., description="The trending topic or hashtag")
    score: float = Field(
        ..., 
        ge=0.0, 
        le=1.0, 
        description="Trending score (0.0-1.0)"
    )
    tweet_count: int = Field(..., ge=0, description="Number of tweets for this topic")
    related_keywords: List[str] = Field(default_factory=list)
    is_telecom_related: bool = Field(default=False)
    telecom_boost_applied: bool = Field(default=False)
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class TrendingResponse(BaseModel):
    """Response model for trending topics."""
    trending: List[TrendingTopic] = Field(..., description="List of trending topics")
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    cache_status: str = Field(..., description="Cache hit/miss status")
    total_topics: int = Field(..., ge=0)


class HealthStatus(BaseModel):
    """Health check response model."""
    status: str = Field(..., description="Service health status")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(..., description="Service version")
    dependencies: Dict[str, str] = Field(default_factory=dict)
    uptime_seconds: float = Field(..., ge=0)


class MetricsResponse(BaseModel):
    """Service metrics response model."""
    requests_total: int = Field(..., ge=0)
    requests_per_minute: float = Field(..., ge=0)
    cache_hit_rate: float = Field(..., ge=0.0, le=1.0)
    average_response_time_ms: float = Field(..., ge=0)
    twitter_api_calls_remaining: int = Field(..., ge=0)
    active_connections: int = Field(..., ge=0)
    memory_usage_mb: float = Field(..., ge=0)
    cpu_usage_percent: float = Field(..., ge=0.0, le=100.0)


class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(default=None)
    correlation_id: str = Field(..., description="Request correlation ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TelecomKeywordConfig(BaseModel):
    """Configuration for telecom keyword detection and scoring."""
    primary_keywords: List[str] = Field(
        default=[
            "5G", "Nokia", "eMBB", "URLLC", "mMTC", "RAN", "core network",
            "network slicing", "edge computing", "IoT", "private network",
            "spectrum", "baseband", "antenna", "cell tower", "LTE", "4G"
        ]
    )
    secondary_keywords: List[str] = Field(
        default=[
            "telecommunications", "wireless", "mobile network", "carrier",
            "operator", "infrastructure", "broadband", "fiber", "backhaul"
        ]
    )
    boost_multiplier: float = Field(default=1.5, ge=1.0, le=3.0)
    min_score_threshold: float = Field(default=0.1, ge=0.0, le=1.0)


class CacheConfig(BaseModel):
    """Cache configuration model."""
    default_expire_seconds: int = Field(default=300, ge=60)
    trending_expire_seconds: int = Field(default=600, ge=300)
    search_expire_seconds: int = Field(default=180, ge=60)
    max_cache_size_mb: int = Field(default=100, ge=10)
