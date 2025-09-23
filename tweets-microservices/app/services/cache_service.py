"""Redis cache service with expiration and invalidation strategies."""

import json
import hashlib
from datetime import datetime, timedelta
from typing import Any, Optional, Dict, List, Union
import redis.asyncio as redis
import structlog
from contextlib import asynccontextmanager

from ..config import settings
from ..models import TweetData, TrendingTopic


logger = structlog.get_logger(__name__)


class CacheError(Exception):
    """Custom exception for cache-related errors."""
    pass


class CacheService:
    """Redis-based cache service with async support."""
    
    def __init__(self):
        self._redis: Optional[redis.Redis] = None
        self._connected = False
        self.key_prefix = "tweets_ms:"
        
        # Cache key patterns
        self.SEARCH_HASHTAGS_KEY = f"{self.key_prefix}search:hashtags:"
        self.SEARCH_KEYWORDS_KEY = f"{self.key_prefix}search:keywords:"
        self.TRENDING_KEY = f"{self.key_prefix}trending:all"
        self.TRENDING_TELECOM_KEY = f"{self.key_prefix}trending:telecom"
        self.METRICS_KEY = f"{self.key_prefix}metrics"
        self.HEALTH_KEY = f"{self.key_prefix}health"
        
        # Default expiration times
        self.default_expire = settings.cache_expire_seconds
        self.trending_expire = settings.trending_cache_expire
        self.search_expire = settings.search_cache_expire
    
    async def connect(self) -> None:
        """Connect to Redis."""
        if self._redis is None:
            try:
                redis_config = settings.redis_config
                self._redis = redis.Redis.from_url(
                    redis_config['url'],
                    password=redis_config.get('password'),
                    decode_responses=redis_config.get('decode_responses', True),
                    retry_on_timeout=redis_config.get('retry_on_timeout', True),
                    socket_keepalive=redis_config.get('socket_keepalive', True),
                    socket_keepalive_options=redis_config.get('socket_keepalive_options', {}),
                    ssl_cert_reqs=redis_config.get('ssl_cert_reqs')
                )
                
                # Test connection
                await self._redis.ping()
                self._connected = True
                
                logger.info("Connected to Redis cache", redis_url=settings.redis_url)
                
            except Exception as e:
                logger.error("Failed to connect to Redis", error=str(e))
                raise CacheError(f"Redis connection failed: {str(e)}")
    
    async def disconnect(self) -> None:
        """Disconnect from Redis."""
        if self._redis:
            try:
                await self._redis.aclose()
                self._connected = False
                logger.info("Disconnected from Redis cache")
            except Exception as e:
                logger.warning("Error disconnecting from Redis", error=str(e))
            finally:
                self._redis = None
    
    @property
    def redis(self) -> redis.Redis:
        """Get Redis client, ensuring connection."""
        if not self._redis or not self._connected:
            raise CacheError("Cache service not connected. Call connect() first.")
        return self._redis
    
    def _generate_cache_key(self, key_pattern: str, *args: Any) -> str:
        """Generate a cache key from pattern and arguments."""
        # Convert arguments to strings and create a hash for consistency
        arg_str = ":".join(str(arg) for arg in args)
        key_hash = hashlib.md5(arg_str.encode()).hexdigest()[:12]
        return f"{key_pattern}{key_hash}"
    
    def _serialize_data(self, data: Any) -> str:
        """Serialize data for Redis storage."""
        if isinstance(data, (list, dict)):
            return json.dumps(data, default=str, ensure_ascii=False)
        return str(data)
    
    def _deserialize_data(self, data: str) -> Any:
        """Deserialize data from Redis."""
        if not data:
            return None
        
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return data
    
    async def get(self, key: str, correlation_id: Optional[str] = None) -> Any:
        """Get a value from cache."""
        try:
            data = await self.redis.get(key)
            if data is None:
                logger.debug("Cache miss", key=key, correlation_id=correlation_id)
                return None
            
            logger.debug("Cache hit", key=key, correlation_id=correlation_id)
            return self._deserialize_data(data)
            
        except Exception as e:
            logger.error("Cache get error", key=key, error=str(e), correlation_id=correlation_id)
            return None
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire_seconds: Optional[int] = None,
        correlation_id: Optional[str] = None
    ) -> bool:
        """Set a value in cache with optional expiration."""
        try:
            serialized_value = self._serialize_data(value)
            expire_time = expire_seconds or self.default_expire
            
            await self.redis.setex(key, expire_time, serialized_value)
            
            logger.debug(
                "Cache set", 
                key=key, 
                expire_seconds=expire_time,
                correlation_id=correlation_id
            )
            return True
            
        except Exception as e:
            logger.error("Cache set error", key=key, error=str(e), correlation_id=correlation_id)
            return False
    
    async def delete(self, key: str, correlation_id: Optional[str] = None) -> bool:
        """Delete a key from cache."""
        try:
            result = await self.redis.delete(key)
            logger.debug("Cache delete", key=key, deleted=bool(result), correlation_id=correlation_id)
            return bool(result)
            
        except Exception as e:
            logger.error("Cache delete error", key=key, error=str(e), correlation_id=correlation_id)
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists in cache."""
        try:
            return bool(await self.redis.exists(key))
        except Exception as e:
            logger.error("Cache exists check error", key=key, error=str(e))
            return False
    
    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration for a key."""
        try:
            return bool(await self.redis.expire(key, seconds))
        except Exception as e:
            logger.error("Cache expire error", key=key, error=str(e))
            return False
    
    async def ttl(self, key: str) -> int:
        """Get time to live for a key."""
        try:
            return await self.redis.ttl(key)
        except Exception as e:
            logger.error("Cache TTL error", key=key, error=str(e))
            return -1
    
    async def flush_pattern(self, pattern: str, correlation_id: Optional[str] = None) -> int:
        """Delete all keys matching a pattern."""
        try:
            keys = await self.redis.keys(pattern)
            if keys:
                deleted = await self.redis.delete(*keys)
                logger.info(
                    "Cache pattern flush", 
                    pattern=pattern, 
                    deleted_count=deleted,
                    correlation_id=correlation_id
                )
                return deleted
            return 0
            
        except Exception as e:
            logger.error("Cache pattern flush error", pattern=pattern, error=str(e), correlation_id=correlation_id)
            return 0
    
    # Tweet search caching methods
    
    async def get_hashtag_search(
        self, 
        hashtags: List[str], 
        language: Optional[str] = None,
        correlation_id: Optional[str] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """Get cached hashtag search results."""
        cache_key = self._generate_cache_key(
            self.SEARCH_HASHTAGS_KEY, 
            sorted(hashtags), 
            language or "all"
        )
        
        cached_data = await self.get(cache_key, correlation_id)
        if cached_data:
            return cached_data.get("tweets", [])
        return None
    
    async def set_hashtag_search(
        self,
        hashtags: List[str],
        language: Optional[str],
        tweets: List[TweetData],
        correlation_id: Optional[str] = None
    ) -> bool:
        """Cache hashtag search results."""
        cache_key = self._generate_cache_key(
            self.SEARCH_HASHTAGS_KEY,
            sorted(hashtags),
            language or "all"
        )
        
        # Convert TweetData objects to dict for serialization
        tweets_data = [tweet.dict() for tweet in tweets]
        
        cache_data = {
            "tweets": tweets_data,
            "cached_at": datetime.utcnow().isoformat(),
            "search_params": {
                "hashtags": hashtags,
                "language": language
            }
        }
        
        return await self.set(cache_key, cache_data, self.search_expire, correlation_id)
    
    async def get_keyword_search(
        self,
        keywords: List[str],
        language: Optional[str] = None,
        correlation_id: Optional[str] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """Get cached keyword search results."""
        cache_key = self._generate_cache_key(
            self.SEARCH_KEYWORDS_KEY,
            sorted(keywords),
            language or "all"
        )
        
        cached_data = await self.get(cache_key, correlation_id)
        if cached_data:
            return cached_data.get("tweets", [])
        return None
    
    async def set_keyword_search(
        self,
        keywords: List[str],
        language: Optional[str],
        tweets: List[TweetData],
        correlation_id: Optional[str] = None
    ) -> bool:
        """Cache keyword search results."""
        cache_key = self._generate_cache_key(
            self.SEARCH_KEYWORDS_KEY,
            sorted(keywords),
            language or "all"
        )
        
        # Convert TweetData objects to dict for serialization
        tweets_data = [tweet.dict() for tweet in tweets]
        
        cache_data = {
            "tweets": tweets_data,
            "cached_at": datetime.utcnow().isoformat(),
            "search_params": {
                "keywords": keywords,
                "language": language
            }
        }
        
        return await self.set(cache_key, cache_data, self.search_expire, correlation_id)
    
    # Trending topics caching methods
    
    async def get_trending_topics(self, correlation_id: Optional[str] = None) -> Optional[List[Dict[str, Any]]]:
        """Get cached trending topics."""
        cached_data = await self.get(self.TRENDING_KEY, correlation_id)
        if cached_data:
            return cached_data.get("topics", [])
        return None
    
    async def set_trending_topics(
        self,
        topics: List[TrendingTopic],
        correlation_id: Optional[str] = None
    ) -> bool:
        """Cache trending topics."""
        # Convert TrendingTopic objects to dict for serialization
        topics_data = [topic.dict() for topic in topics]
        
        cache_data = {
            "topics": topics_data,
            "cached_at": datetime.utcnow().isoformat(),
            "total_count": len(topics)
        }
        
        return await self.set(self.TRENDING_KEY, cache_data, self.trending_expire, correlation_id)
    
    async def get_trending_telecom_topics(self, correlation_id: Optional[str] = None) -> Optional[List[Dict[str, Any]]]:
        """Get cached telecom trending topics."""
        cached_data = await self.get(self.TRENDING_TELECOM_KEY, correlation_id)
        if cached_data:
            return cached_data.get("topics", [])
        return None
    
    async def set_trending_telecom_topics(
        self,
        topics: List[TrendingTopic],
        correlation_id: Optional[str] = None
    ) -> bool:
        """Cache telecom trending topics."""
        # Convert TrendingTopic objects to dict for serialization
        topics_data = [topic.dict() for topic in topics]
        
        cache_data = {
            "topics": topics_data,
            "cached_at": datetime.utcnow().isoformat(),
            "total_count": len(topics)
        }
        
        return await self.set(self.TRENDING_TELECOM_KEY, cache_data, self.trending_expire, correlation_id)
    
    # Cache invalidation methods
    
    async def invalidate_all_searches(self, correlation_id: Optional[str] = None) -> int:
        """Invalidate all search caches."""
        hashtag_pattern = f"{self.SEARCH_HASHTAGS_KEY}*"
        keyword_pattern = f"{self.SEARCH_KEYWORDS_KEY}*"
        
        hashtag_deleted = await self.flush_pattern(hashtag_pattern, correlation_id)
        keyword_deleted = await self.flush_pattern(keyword_pattern, correlation_id)
        
        return hashtag_deleted + keyword_deleted
    
    async def invalidate_trending_caches(self, correlation_id: Optional[str] = None) -> int:
        """Invalidate trending topic caches."""
        trending_pattern = f"{self.key_prefix}trending:*"
        return await self.flush_pattern(trending_pattern, correlation_id)
    
    async def invalidate_all_caches(self, correlation_id: Optional[str] = None) -> int:
        """Invalidate all caches."""
        pattern = f"{self.key_prefix}*"
        return await self.flush_pattern(pattern, correlation_id)
    
    # Metrics and monitoring
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        try:
            info = await self.redis.info()
            
            return {
                "connected_clients": info.get("connected_clients", 0),
                "used_memory": info.get("used_memory", 0),
                "used_memory_human": info.get("used_memory_human", "0B"),
                "keyspace_hits": info.get("keyspace_hits", 0),
                "keyspace_misses": info.get("keyspace_misses", 0),
                "total_commands_processed": info.get("total_commands_processed", 0),
                "instantaneous_ops_per_sec": info.get("instantaneous_ops_per_sec", 0),
            }
            
        except Exception as e:
            logger.error("Failed to get cache stats", error=str(e))
            return {}
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform cache health check."""
        try:
            start_time = datetime.utcnow()
            await self.redis.ping()
            response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            
            stats = await self.get_cache_stats()
            
            return {
                "status": "healthy",
                "connected": self._connected,
                "response_time_ms": response_time,
                "stats": stats
            }
            
        except Exception as e:
            logger.error("Cache health check failed", error=str(e))
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e)
            }


# Global cache service instance
cache_service = CacheService()


@asynccontextmanager
async def get_cache():
    """Async context manager for cache service."""
    try:
        if not cache_service._connected:
            await cache_service.connect()
        yield cache_service
    except Exception as e:
        logger.error("Error in cache context manager", error=str(e))
        raise
    finally:
        # Don't disconnect here as the service should remain connected
        pass
