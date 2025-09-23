"""Pytest configuration and fixtures for the test suite."""

import asyncio
import pytest
import pytest_asyncio
from datetime import datetime
from typing import AsyncGenerator, Generator, List
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient
import redis.asyncio as redis

from app.main import app
from app.config import settings
from app.models import TweetData, TrendingTopic
from app.services.twitter_service import TwitterService
from app.services.cache_service import CacheService
from app.services.trend_analyzer import TrendAnalyzer


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def client() -> TestClient:
    """Create a test client for the FastAPI application."""
    return TestClient(app)


@pytest.fixture
def sample_tweet_data() -> List[TweetData]:
    """Create sample tweet data for testing."""
    return [
        TweetData(
            id="1234567890",
            text="Nokia is leading the 5G revolution with advanced eMBB technology! #5G #Nokia",
            author="tech_news",
            created_at=datetime.utcnow(),
            engagement_score=0.8,
            retweet_count=50,
            like_count=120,
            reply_count=25,
            is_telecom_related=True,
            telecom_keywords=["nokia", "5g", "embb"]
        ),
        TweetData(
            id="1234567891",
            text="Just had lunch at a great restaurant! The food was amazing.",
            author="foodie_user",
            created_at=datetime.utcnow(),
            engagement_score=0.3,
            retweet_count=2,
            like_count=15,
            reply_count=3,
            is_telecom_related=False,
            telecom_keywords=[]
        ),
        TweetData(
            id="1234567892",
            text="Edge computing and network slicing are transforming the telecom industry #EdgeComputing",
            author="telecom_expert",
            created_at=datetime.utcnow(),
            engagement_score=0.9,
            retweet_count=75,
            like_count=200,
            reply_count=40,
            is_telecom_related=True,
            telecom_keywords=["edge computing", "network slicing", "telecom"]
        )
    ]


@pytest.fixture
def sample_trending_topics() -> List[TrendingTopic]:
    """Create sample trending topics for testing."""
    return [
        TrendingTopic(
            topic="#5G",
            score=0.95,
            tweet_count=150,
            related_keywords=["nokia", "embb", "network"],
            is_telecom_related=True,
            telecom_boost_applied=True
        ),
        TrendingTopic(
            topic="#AI",
            score=0.75,
            tweet_count=80,
            related_keywords=["machine learning", "artificial intelligence"],
            is_telecom_related=False,
            telecom_boost_applied=False
        ),
        TrendingTopic(
            topic="Network Slicing",
            score=0.85,
            tweet_count=45,
            related_keywords=["5g", "ran", "core network"],
            is_telecom_related=True,
            telecom_boost_applied=True
        )
    ]


@pytest_asyncio.fixture
async def mock_twitter_service() -> AsyncGenerator[TwitterService, None]:
    """Create a mock Twitter service for testing."""
    service = TwitterService()
    service._client = AsyncMock()
    service._connected = True
    
    # Mock the rate limiter
    service.rate_limiter = MagicMock()
    service.rate_limiter.acquire = AsyncMock()
    service.rate_limiter.remaining_requests = 450
    
    yield service


@pytest_asyncio.fixture
async def mock_cache_service() -> AsyncGenerator[CacheService, None]:
    """Create a mock cache service for testing."""
    service = CacheService()
    service._redis = AsyncMock()
    service._connected = True
    
    yield service


@pytest.fixture
def mock_trend_analyzer() -> TrendAnalyzer:
    """Create a mock trend analyzer for testing."""
    return TrendAnalyzer()


@pytest.fixture
def mock_twitter_api_response():
    """Mock Twitter API response data."""
    return {
        "data": [
            {
                "id": "1234567890",
                "text": "Nokia is leading the 5G revolution with advanced eMBB technology! #5G #Nokia",
                "author_id": "user123",
                "created_at": "2023-12-01T10:00:00.000Z",
                "public_metrics": {
                    "retweet_count": 50,
                    "like_count": 120,
                    "reply_count": 25,
                    "quote_count": 10
                },
                "lang": "en"
            },
            {
                "id": "1234567891",
                "text": "Edge computing is transforming telecommunications #EdgeComputing",
                "author_id": "user456",
                "created_at": "2023-12-01T09:30:00.000Z",
                "public_metrics": {
                    "retweet_count": 30,
                    "like_count": 85,
                    "reply_count": 15,
                    "quote_count": 5
                },
                "lang": "en"
            }
        ],
        "includes": {
            "users": [
                {
                    "id": "user123",
                    "name": "Tech News",
                    "username": "tech_news"
                },
                {
                    "id": "user456",
                    "name": "Telecom Expert",
                    "username": "telecom_expert"
                }
            ]
        },
        "meta": {
            "result_count": 2
        }
    }


@pytest.fixture
def correlation_id() -> str:
    """Generate a correlation ID for testing."""
    return "test-correlation-id"


# Mock settings for testing
@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):
    """Mock settings for testing environment."""
    monkeypatch.setattr(settings, "twitter_api_key", "test_api_key")
    monkeypatch.setattr(settings, "twitter_api_secret", "test_api_secret")
    monkeypatch.setattr(settings, "twitter_access_token", "test_access_token")
    monkeypatch.setattr(settings, "twitter_access_token_secret", "test_access_token_secret")
    monkeypatch.setattr(settings, "twitter_bearer_token", "test_bearer_token")
    monkeypatch.setattr(settings, "redis_url", "redis://localhost:6379/1")
    monkeypatch.setattr(settings, "api_key", None)  # Disable API key auth for tests
    monkeypatch.setattr(settings, "environment", "testing")


# Custom pytest markers
pytest_plugins = ["pytest_asyncio"]

# Configure asyncio mode
asyncio_mode = "auto"
