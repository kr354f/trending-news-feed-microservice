"""Twitter API v2 service with async/await patterns and rate limiting."""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
import httpx
import structlog
from urllib.parse import urlencode

from ..config import settings
from ..models import TweetData, LanguageCode


logger = structlog.get_logger(__name__)


class TwitterAPIError(Exception):
    """Custom exception for Twitter API errors."""
    def __init__(self, message: str, status_code: Optional[int] = None, response_data: Optional[dict] = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data or {}
        super().__init__(self.message)


class RateLimiter:
    """Rate limiter for Twitter API compliance."""
    
    def __init__(self, max_requests: int = 450, window_seconds: int = 900):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = []
        self._lock = asyncio.Lock()
    
    async def acquire(self) -> None:
        """Acquire a rate limit slot, waiting if necessary."""
        async with self._lock:
            now = datetime.utcnow()
            cutoff = now - timedelta(seconds=self.window_seconds)
            
            # Remove old requests
            self.requests = [req_time for req_time in self.requests if req_time > cutoff]
            
            if len(self.requests) >= self.max_requests:
                # Need to wait
                oldest_request = min(self.requests)
                wait_until = oldest_request + timedelta(seconds=self.window_seconds)
                wait_seconds = (wait_until - now).total_seconds()
                
                if wait_seconds > 0:
                    logger.warning("Rate limit reached, waiting", wait_seconds=wait_seconds)
                    await asyncio.sleep(wait_seconds)
            
            self.requests.append(now)
    
    @property
    def remaining_requests(self) -> int:
        """Get the number of remaining requests in the current window."""
        now = datetime.utcnow()
        cutoff = now - timedelta(seconds=self.window_seconds)
        active_requests = [req_time for req_time in self.requests if req_time > cutoff]
        return max(0, self.max_requests - len(active_requests))


class TwitterService:
    """Service for interacting with Twitter API v2."""
    
    def __init__(self):
        self.base_url = "https://api.twitter.com/2"
        self.rate_limiter = RateLimiter(
            max_requests=settings.twitter_rate_limit_requests,
            window_seconds=settings.twitter_rate_limit_window
        )
        self._client: Optional[httpx.AsyncClient] = None
        self.tweet_fields = [
            "id", "text", "author_id", "created_at", "public_metrics",
            "context_annotations", "entities", "lang", "conversation_id"
        ]
        self.user_fields = ["id", "name", "username", "public_metrics"]
        self.expansions = ["author_id"]
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
    
    async def connect(self) -> None:
        """Initialize the HTTP client."""
        if self._client is None:
            headers = {
                "Authorization": f"Bearer {settings.twitter_bearer_token}",
                "Content-Type": "application/json",
            }
            
            self._client = httpx.AsyncClient(
                headers=headers,
                timeout=httpx.Timeout(30.0),
                limits=httpx.Limits(max_keepalive_connections=10, max_connections=100)
            )
            
            logger.info("Twitter API client initialized")
    
    async def disconnect(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
            logger.info("Twitter API client disconnected")
    
    @property
    def client(self) -> httpx.AsyncClient:
        """Get the HTTP client, ensuring it's initialized."""
        if self._client is None:
            raise RuntimeError("Twitter service not connected. Use async context manager.")
        return self._client
    
    async def _make_request(
        self, 
        endpoint: str, 
        params: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Make a rate-limited request to Twitter API."""
        await self.rate_limiter.acquire()
        
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        try:
            logger.info(
                "Making Twitter API request",
                url=url,
                params=params,
                correlation_id=correlation_id,
                remaining_requests=self.rate_limiter.remaining_requests
            )
            
            response = await self.client.get(url, params=params)
            
            # Handle rate limiting from Twitter
            if response.status_code == 429:
                reset_time = response.headers.get("x-rate-limit-reset")
                if reset_time:
                    reset_datetime = datetime.fromtimestamp(int(reset_time), tz=timezone.utc)
                    wait_seconds = (reset_datetime - datetime.now(timezone.utc)).total_seconds()
                    logger.warning("Twitter rate limit exceeded, waiting", wait_seconds=wait_seconds)
                    await asyncio.sleep(max(wait_seconds, 0))
                    return await self._make_request(endpoint, params, correlation_id)
            
            response.raise_for_status()
            return response.json()
            
        except httpx.HTTPStatusError as e:
            error_data = {}
            try:
                error_data = e.response.json()
            except (json.JSONDecodeError, AttributeError):
                pass
            
            logger.error(
                "Twitter API HTTP error",
                status_code=e.response.status_code,
                error_data=error_data,
                correlation_id=correlation_id
            )
            
            raise TwitterAPIError(
                f"Twitter API error: {e.response.status_code}",
                status_code=e.response.status_code,
                response_data=error_data
            )
        
        except httpx.RequestError as e:
            logger.error("Twitter API request error", error=str(e), correlation_id=correlation_id)
            raise TwitterAPIError(f"Request failed: {str(e)}")
    
    def _parse_tweet_data(self, tweet_raw: Dict[str, Any], users_lookup: Dict[str, Dict]) -> TweetData:
        """Parse raw tweet data into TweetData model."""
        author_id = tweet_raw.get("author_id", "unknown")
        author_info = users_lookup.get(author_id, {})
        author_username = author_info.get("username", "unknown")
        
        # Parse public metrics
        metrics = tweet_raw.get("public_metrics", {})
        retweet_count = metrics.get("retweet_count", 0)
        like_count = metrics.get("like_count", 0)
        reply_count = metrics.get("reply_count", 0)
        quote_count = metrics.get("quote_count", 0)
        
        # Calculate engagement score
        total_engagement = retweet_count + like_count + reply_count + quote_count
        max_engagement = max(total_engagement, 1)  # Avoid division by zero
        engagement_score = min(total_engagement / (max_engagement * 10), 1.0)
        
        # Parse created_at
        created_at_str = tweet_raw.get("created_at", datetime.utcnow().isoformat())
        try:
            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
        except ValueError:
            created_at = datetime.utcnow()
        
        return TweetData(
            id=tweet_raw["id"],
            text=tweet_raw["text"],
            author=author_username,
            created_at=created_at,
            engagement_score=engagement_score,
            retweet_count=retweet_count,
            like_count=like_count,
            reply_count=reply_count
        )
    
    async def search_tweets_by_hashtags(
        self,
        hashtags: List[str],
        language: Optional[LanguageCode] = None,
        max_results: int = 10,
        correlation_id: Optional[str] = None
    ) -> List[TweetData]:
        """Search for tweets by hashtags."""
        # Build query
        query_parts = []
        for hashtag in hashtags:
            if not hashtag.startswith("#"):
                hashtag = f"#{hashtag}"
            query_parts.append(hashtag)
        
        query = " OR ".join(query_parts)
        
        # Add language filter if specified
        if language:
            query += f" lang:{language.value}"
        
        # Exclude retweets for better quality
        query += " -is:retweet"
        
        params = {
            "query": query,
            "max_results": min(max_results, 100),
            "tweet.fields": ",".join(self.tweet_fields),
            "user.fields": ",".join(self.user_fields),
            "expansions": ",".join(self.expansions)
        }
        
        logger.info(
            "Searching tweets by hashtags",
            hashtags=hashtags,
            query=query,
            correlation_id=correlation_id
        )
        
        try:
            response = await self._make_request("tweets/search/recent", params, correlation_id)
            
            # Parse users for lookup
            users_lookup = {}
            if "includes" in response and "users" in response["includes"]:
                for user in response["includes"]["users"]:
                    users_lookup[user["id"]] = user
            
            # Parse tweets
            tweets = []
            if "data" in response:
                for tweet_raw in response["data"]:
                    try:
                        tweet = self._parse_tweet_data(tweet_raw, users_lookup)
                        tweets.append(tweet)
                    except Exception as e:
                        logger.warning(
                            "Failed to parse tweet",
                            tweet_id=tweet_raw.get("id", "unknown"),
                            error=str(e),
                            correlation_id=correlation_id
                        )
            
            logger.info(
                "Successfully retrieved hashtag tweets",
                count=len(tweets),
                correlation_id=correlation_id
            )
            
            return tweets
            
        except TwitterAPIError:
            raise
        except Exception as e:
            logger.error("Unexpected error searching hashtag tweets", error=str(e), correlation_id=correlation_id)
            raise TwitterAPIError(f"Failed to search tweets: {str(e)}")
    
    async def search_tweets_by_keywords(
        self,
        keywords: List[str],
        language: Optional[LanguageCode] = None,
        max_results: int = 10,
        correlation_id: Optional[str] = None
    ) -> List[TweetData]:
        """Search for tweets by keywords/topics."""
        # Build query with OR logic for keywords
        keyword_queries = []
        for keyword in keywords:
            # Use quotes for exact phrase matching
            if " " in keyword:
                keyword_queries.append(f'"{keyword}"')
            else:
                keyword_queries.append(keyword)
        
        query = " OR ".join(keyword_queries)
        
        # Add language filter if specified
        if language:
            query += f" lang:{language.value}"
        
        # Exclude retweets for better quality
        query += " -is:retweet"
        
        params = {
            "query": query,
            "max_results": min(max_results, 100),
            "tweet.fields": ",".join(self.tweet_fields),
            "user.fields": ",".join(self.user_fields),
            "expansions": ",".join(self.expansions)
        }
        
        logger.info(
            "Searching tweets by keywords",
            keywords=keywords,
            query=query,
            correlation_id=correlation_id
        )
        
        try:
            response = await self._make_request("tweets/search/recent", params, correlation_id)
            
            # Parse users for lookup
            users_lookup = {}
            if "includes" in response and "users" in response["includes"]:
                for user in response["includes"]["users"]:
                    users_lookup[user["id"]] = user
            
            # Parse tweets
            tweets = []
            if "data" in response:
                for tweet_raw in response["data"]:
                    try:
                        tweet = self._parse_tweet_data(tweet_raw, users_lookup)
                        tweets.append(tweet)
                    except Exception as e:
                        logger.warning(
                            "Failed to parse tweet",
                            tweet_id=tweet_raw.get("id", "unknown"),
                            error=str(e),
                            correlation_id=correlation_id
                        )
            
            logger.info(
                "Successfully retrieved keyword tweets",
                count=len(tweets),
                correlation_id=correlation_id
            )
            
            return tweets
            
        except TwitterAPIError:
            raise
        except Exception as e:
            logger.error("Unexpected error searching keyword tweets", error=str(e), correlation_id=correlation_id)
            raise TwitterAPIError(f"Failed to search tweets: {str(e)}")
    
    async def get_trending_topics(
        self,
        woeid: int = 1,  # Worldwide
        correlation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get trending topics from Twitter (Note: This requires Twitter API v1.1)."""
        # Note: Twitter API v2 doesn't have trends endpoints yet
        # This is a placeholder for when they become available
        logger.warning(
            "Trending topics endpoint not available in Twitter API v2",
            correlation_id=correlation_id
        )
        return []
    
    async def health_check(self, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        """Perform a health check against Twitter API."""
        try:
            # Simple request to verify API connectivity
            params = {
                "query": "hello",
                "max_results": 1,
                "tweet.fields": "id"
            }
            
            await self._make_request("tweets/search/recent", params, correlation_id)
            
            return {
                "status": "healthy",
                "remaining_requests": self.rate_limiter.remaining_requests,
                "connected": self._client is not None
            }
            
        except Exception as e:
            logger.error("Twitter API health check failed", error=str(e), correlation_id=correlation_id)
            return {
                "status": "unhealthy",
                "error": str(e),
                "remaining_requests": self.rate_limiter.remaining_requests,
                "connected": self._client is not None
            }


# Global Twitter service instance
twitter_service = TwitterService()
