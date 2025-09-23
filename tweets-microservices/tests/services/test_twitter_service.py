"""Unit tests for the Twitter service."""

import pytest
import pytest_asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import httpx

from app.services.twitter_service import TwitterService, TwitterAPIError, RateLimiter
from app.models import TweetData, LanguageCode


class TestRateLimiter:
    """Test cases for the RateLimiter class."""
    
    def test_rate_limiter_initialization(self):
        """Test rate limiter initialization."""
        limiter = RateLimiter(max_requests=100, window_seconds=300)
        assert limiter.max_requests == 100
        assert limiter.window_seconds == 300
        assert limiter.requests == []
    
    @pytest_asyncio.async_test
    async def test_rate_limiter_acquire_within_limit(self):
        """Test acquiring rate limit slot when within limits."""
        limiter = RateLimiter(max_requests=10, window_seconds=60)
        
        # Should acquire without waiting
        await limiter.acquire()
        assert len(limiter.requests) == 1
        assert limiter.remaining_requests == 9
    
    @pytest_asyncio.async_test
    async def test_rate_limiter_remaining_requests(self):
        """Test remaining requests calculation."""
        limiter = RateLimiter(max_requests=5, window_seconds=60)
        
        # Make some requests
        for _ in range(3):
            await limiter.acquire()
        
        assert limiter.remaining_requests == 2


class TestTwitterService:
    """Test cases for the TwitterService class."""
    
    @pytest_asyncio.async_test
    async def test_service_initialization(self):
        """Test service initialization."""
        service = TwitterService()
        assert service.base_url == "https://api.twitter.com/2"
        assert service._client is None
        assert isinstance(service.rate_limiter, RateLimiter)
    
    @pytest_asyncio.async_test
    async def test_connect_and_disconnect(self):
        """Test service connection and disconnection."""
        service = TwitterService()
        
        await service.connect()
        assert service._client is not None
        assert isinstance(service._client, httpx.AsyncClient)
        
        await service.disconnect()
        assert service._client is None
    
    @pytest_asyncio.async_test
    async def test_context_manager(self):
        """Test service as async context manager."""
        service = TwitterService()
        
        async with service:
            assert service._client is not None
        
        assert service._client is None
    
    @pytest_asyncio.async_test
    async def test_parse_tweet_data(self, mock_twitter_api_response):
        """Test parsing raw Twitter API response to TweetData."""
        service = TwitterService()
        
        # Mock users lookup
        users_lookup = {
            "user123": {"username": "tech_news", "name": "Tech News"}
        }
        
        tweet_raw = mock_twitter_api_response["data"][0]
        parsed_tweet = service._parse_tweet_data(tweet_raw, users_lookup)
        
        assert isinstance(parsed_tweet, TweetData)
        assert parsed_tweet.id == "1234567890"
        assert parsed_tweet.author == "tech_news"
        assert parsed_tweet.retweet_count == 50
        assert parsed_tweet.like_count == 120
        assert parsed_tweet.reply_count == 25
        assert 0.0 <= parsed_tweet.engagement_score <= 1.0
    
    @pytest_asyncio.async_test
    async def test_search_tweets_by_hashtags_success(self, mock_twitter_api_response):
        """Test successful hashtag search."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # Mock the HTTP response
        mock_response = AsyncMock()
        mock_response.json.return_value = mock_twitter_api_response
        mock_response.raise_for_status.return_value = None
        service._client.get.return_value = mock_response
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        
        tweets = await service.search_tweets_by_hashtags(
            hashtags=["#5G", "#Nokia"],
            language=LanguageCode.ENGLISH,
            max_results=10,
            correlation_id="test-123"
        )
        
        assert len(tweets) == 2
        assert all(isinstance(tweet, TweetData) for tweet in tweets)
        service.rate_limiter.acquire.assert_called_once()
    
    @pytest_asyncio.async_test
    async def test_search_tweets_by_hashtags_api_error(self):
        """Test hashtag search with API error."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # Mock HTTP error
        error_response = AsyncMock()
        error_response.status_code = 400
        error_response.json.return_value = {"error": "Bad Request"}
        
        http_error = httpx.HTTPStatusError(
            "Bad Request", 
            request=AsyncMock(), 
            response=error_response
        )
        service._client.get.side_effect = http_error
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        
        with pytest.raises(TwitterAPIError) as exc_info:
            await service.search_tweets_by_hashtags(
                hashtags=["#test"],
                correlation_id="test-123"
            )
        
        assert exc_info.value.status_code == 400
        assert "Twitter API error: 400" in str(exc_info.value)
    
    @pytest_asyncio.async_test
    async def test_search_tweets_by_keywords_success(self, mock_twitter_api_response):
        """Test successful keyword search."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # Mock the HTTP response
        mock_response = AsyncMock()
        mock_response.json.return_value = mock_twitter_api_response
        mock_response.raise_for_status.return_value = None
        service._client.get.return_value = mock_response
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        
        tweets = await service.search_tweets_by_keywords(
            keywords=["5G technology", "Nokia networks"],
            language=LanguageCode.ENGLISH,
            max_results=15,
            correlation_id="test-456"
        )
        
        assert len(tweets) == 2
        assert all(isinstance(tweet, TweetData) for tweet in tweets)
        service.rate_limiter.acquire.assert_called_once()
    
    @pytest_asyncio.async_test
    async def test_rate_limiting_429_response(self, mock_twitter_api_response):
        """Test handling of 429 rate limit response."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # First call returns 429, second call succeeds
        rate_limit_response = AsyncMock()
        rate_limit_response.status_code = 429
        rate_limit_response.headers = {"x-rate-limit-reset": "1640995200"}  # Unix timestamp
        
        success_response = AsyncMock()
        success_response.json.return_value = mock_twitter_api_response
        success_response.raise_for_status.return_value = None
        
        service._client.get.side_effect = [
            httpx.HTTPStatusError("Rate limited", request=AsyncMock(), response=rate_limit_response),
            success_response
        ]
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            tweets = await service.search_tweets_by_hashtags(
                hashtags=["#test"],
                correlation_id="test-rate-limit"
            )
        
        assert len(tweets) == 2
        mock_sleep.assert_called_once()
    
    @pytest_asyncio.async_test
    async def test_health_check_success(self, mock_twitter_api_response):
        """Test successful health check."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # Mock successful response
        mock_response = AsyncMock()
        mock_response.json.return_value = {"data": []}
        mock_response.raise_for_status.return_value = None
        service._client.get.return_value = mock_response
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        service.rate_limiter.remaining_requests = 350
        
        health = await service.health_check("test-health")
        
        assert health["status"] == "healthy"
        assert health["remaining_requests"] == 350
        assert health["connected"] is False  # _client is mocked
    
    @pytest_asyncio.async_test
    async def test_health_check_failure(self):
        """Test health check failure."""
        service = TwitterService()
        service._client = AsyncMock()
        
        # Mock failed response
        service._client.get.side_effect = Exception("Connection failed")
        
        # Mock rate limiter
        service.rate_limiter.acquire = AsyncMock()
        service.rate_limiter.remaining_requests = 350
        
        health = await service.health_check("test-health-fail")
        
        assert health["status"] == "unhealthy"
        assert "Connection failed" in health["error"]
        assert health["remaining_requests"] == 350


class TestTwitterAPIError:
    """Test cases for TwitterAPIError exception."""
    
    def test_twitter_api_error_creation(self):
        """Test creating TwitterAPIError."""
        error = TwitterAPIError(
            message="Rate limit exceeded",
            status_code=429,
            response_data={"error": "rate_limit"}
        )
        
        assert error.message == "Rate limit exceeded"
        assert error.status_code == 429
        assert error.response_data == {"error": "rate_limit"}
        assert str(error) == "Rate limit exceeded"
    
    def test_twitter_api_error_defaults(self):
        """Test TwitterAPIError with default values."""
        error = TwitterAPIError("Generic error")
        
        assert error.message == "Generic error"
        assert error.status_code is None
        assert error.response_data == {}
