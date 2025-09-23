"""API routes for the Trending Tweets Microservice."""

import time
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
import psutil
import structlog
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Header, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from ..config import settings
from ..models import (
    HashtagSearchRequest, TopicSearchRequest, TweetSearchResponse,
    TrendingResponse, HealthStatus, MetricsResponse, ErrorResponse,
    TweetData, TrendingTopic, LanguageCode
)
from ..services.twitter_service import twitter_service, TwitterAPIError
from ..services.cache_service import cache_service, get_cache
from ..services.trend_analyzer import trend_analyzer


logger = structlog.get_logger(__name__)

# Create API router
router = APIRouter(prefix=settings.api_prefix)

# Security
security = HTTPBearer(auto_error=False)

# Metrics tracking
request_count = 0
request_times = []
service_start_time = time.time()


def get_correlation_id(x_correlation_id: Optional[str] = Header(None)) -> str:
    """Get or generate correlation ID for request tracing."""
    return x_correlation_id or str(uuid.uuid4())


async def verify_api_key(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> bool:
    """Verify API key if authentication is enabled."""
    if not settings.api_key:
        return True  # No authentication required
    
    if not credentials:
        raise HTTPException(status_code=401, detail="API key required")
    
    if credentials.credentials != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return True


def track_request_metrics(start_time: float):
    """Track request metrics."""
    global request_count, request_times
    
    request_count += 1
    duration = (time.time() - start_time) * 1000  # Convert to milliseconds
    request_times.append(duration)
    
    # Keep only last 1000 request times to prevent memory issues
    if len(request_times) > 1000:
        request_times = request_times[-1000:]


@router.post("/tweets/search/hashtags", response_model=TweetSearchResponse)
async def search_tweets_by_hashtags(
    request: HashtagSearchRequest,
    background_tasks: BackgroundTasks,
    correlation_id: str = Depends(get_correlation_id),
    authenticated: bool = Depends(verify_api_key)
):
    """
    Search for tweets by hashtags with caching support.
    
    This endpoint searches for tweets containing specific hashtags,
    analyzes them for telecom relevance, and returns enriched results.
    """
    start_time = time.time()
    
    logger.info(
        "Hashtag search request received",
        hashtags=request.hashtags,
        language=request.language,
        max_results=request.max_results,
        correlation_id=correlation_id
    )
    
    try:
        # Check cache first
        async with get_cache() as cache:
            cached_tweets = await cache.get_hashtag_search(
                request.hashtags,
                request.language.value if request.language else None,
                correlation_id
            )
            
            if cached_tweets:
                logger.info("Serving hashtag search from cache", correlation_id=correlation_id)
                
                # Convert cached data back to TweetData objects
                tweets = [TweetData(**tweet_data) for tweet_data in cached_tweets]
                
                background_tasks.add_task(track_request_metrics, start_time)
                
                return TweetSearchResponse(
                    tweets=tweets,
                    cached=True,
                    total_count=len(tweets),
                    search_metadata={
                        "hashtags": request.hashtags,
                        "language": request.language.value if request.language else None,
                        "cache_hit": True
                    }
                )
        
        # Not in cache, fetch from Twitter API
        async with twitter_service:
            await twitter_service.connect()
            
            raw_tweets = await twitter_service.search_tweets_by_hashtags(
                hashtags=request.hashtags,
                language=request.language,
                max_results=request.max_results,
                correlation_id=correlation_id
            )
        
        # Analyze tweets for telecom keywords and scoring
        analyzed_tweets = trend_analyzer.analyze_tweets(raw_tweets, correlation_id)
        
        # Cache the results
        async with get_cache() as cache:
            await cache.set_hashtag_search(
                request.hashtags,
                request.language.value if request.language else None,
                analyzed_tweets,
                correlation_id
            )
        
        background_tasks.add_task(track_request_metrics, start_time)
        
        logger.info(
            "Hashtag search completed",
            tweet_count=len(analyzed_tweets),
            telecom_related=sum(1 for t in analyzed_tweets if t.is_telecom_related),
            correlation_id=correlation_id
        )
        
        return TweetSearchResponse(
            tweets=analyzed_tweets,
            cached=False,
            total_count=len(analyzed_tweets),
            search_metadata={
                "hashtags": request.hashtags,
                "language": request.language.value if request.language else None,
                "cache_hit": False,
                "telecom_related_count": sum(1 for t in analyzed_tweets if t.is_telecom_related)
            }
        )
        
    except TwitterAPIError as e:
        logger.error(
            "Twitter API error in hashtag search",
            error=e.message,
            status_code=e.status_code,
            correlation_id=correlation_id
        )
        raise HTTPException(
            status_code=e.status_code or 500,
            detail=ErrorResponse(
                error="TwitterAPIError",
                message=e.message,
                details=e.response_data,
                correlation_id=correlation_id
            ).dict()
        )
    
    except Exception as e:
        logger.error("Unexpected error in hashtag search", error=str(e), correlation_id=correlation_id)
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error="InternalServerError",
                message="An unexpected error occurred",
                correlation_id=correlation_id
            ).dict()
        )


@router.post("/tweets/search/topic", response_model=TweetSearchResponse)
async def search_tweets_by_topic(
    request: TopicSearchRequest,
    background_tasks: BackgroundTasks,
    correlation_id: str = Depends(get_correlation_id),
    authenticated: bool = Depends(verify_api_key)
):
    """
    Search for tweets by keywords/topics with caching support.
    
    This endpoint searches for tweets containing specific keywords or topics,
    analyzes them for telecom relevance, and returns enriched results.
    """
    start_time = time.time()
    
    logger.info(
        "Topic search request received",
        keywords=request.keywords,
        language=request.language,
        max_results=request.max_results,
        correlation_id=correlation_id
    )
    
    try:
        # Check cache first
        async with get_cache() as cache:
            cached_tweets = await cache.get_keyword_search(
                request.keywords,
                request.language.value if request.language else None,
                correlation_id
            )
            
            if cached_tweets:
                logger.info("Serving topic search from cache", correlation_id=correlation_id)
                
                # Convert cached data back to TweetData objects
                tweets = [TweetData(**tweet_data) for tweet_data in cached_tweets]
                
                background_tasks.add_task(track_request_metrics, start_time)
                
                return TweetSearchResponse(
                    tweets=tweets,
                    cached=True,
                    total_count=len(tweets),
                    search_metadata={
                        "keywords": request.keywords,
                        "language": request.language.value if request.language else None,
                        "cache_hit": True
                    }
                )
        
        # Not in cache, fetch from Twitter API
        async with twitter_service:
            await twitter_service.connect()
            
            raw_tweets = await twitter_service.search_tweets_by_keywords(
                keywords=request.keywords,
                language=request.language,
                max_results=request.max_results,
                correlation_id=correlation_id
            )
        
        # Analyze tweets for telecom keywords and scoring
        analyzed_tweets = trend_analyzer.analyze_tweets(raw_tweets, correlation_id)
        
        # Cache the results
        async with get_cache() as cache:
            await cache.set_keyword_search(
                request.keywords,
                request.language.value if request.language else None,
                analyzed_tweets,
                correlation_id
            )
        
        background_tasks.add_task(track_request_metrics, start_time)
        
        logger.info(
            "Topic search completed",
            tweet_count=len(analyzed_tweets),
            telecom_related=sum(1 for t in analyzed_tweets if t.is_telecom_related),
            correlation_id=correlation_id
        )
        
        return TweetSearchResponse(
            tweets=analyzed_tweets,
            cached=False,
            total_count=len(analyzed_tweets),
            search_metadata={
                "keywords": request.keywords,
                "language": request.language.value if request.language else None,
                "cache_hit": False,
                "telecom_related_count": sum(1 for t in analyzed_tweets if t.is_telecom_related)
            }
        )
        
    except TwitterAPIError as e:
        logger.error(
            "Twitter API error in topic search",
            error=e.message,
            status_code=e.status_code,
            correlation_id=correlation_id
        )
        raise HTTPException(
            status_code=e.status_code or 500,
            detail=ErrorResponse(
                error="TwitterAPIError",
                message=e.message,
                details=e.response_data,
                correlation_id=correlation_id
            ).dict()
        )
    
    except Exception as e:
        logger.error("Unexpected error in topic search", error=str(e), correlation_id=correlation_id)
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error="InternalServerError",
                message="An unexpected error occurred",
                correlation_id=correlation_id
            ).dict()
        )


@router.get("/trending", response_model=TrendingResponse)
async def get_trending_topics(
    background_tasks: BackgroundTasks,
    max_topics: int = Query(default=10, ge=1, le=50, description="Maximum number of trending topics"),
    correlation_id: str = Depends(get_correlation_id),
    authenticated: bool = Depends(verify_api_key)
):
    """
    Get trending topics from recent tweets.
    
    This endpoint analyzes recent tweet searches to determine trending topics,
    with special focus on telecom-related trends.
    """
    start_time = time.time()
    
    logger.info("Trending topics request received", max_topics=max_topics, correlation_id=correlation_id)
    
    try:
        # Check cache first
        async with get_cache() as cache:
            cached_topics = await cache.get_trending_topics(correlation_id)
            
            if cached_topics:
                logger.info("Serving trending topics from cache", correlation_id=correlation_id)
                
                # Convert cached data back to TrendingTopic objects
                topics = [TrendingTopic(**topic_data) for topic_data in cached_topics[:max_topics]]
                
                background_tasks.add_task(track_request_metrics, start_time)
                
                return TrendingResponse(
                    trending=topics,
                    cache_status="hit",
                    total_topics=len(topics)
                )
        
        # Not in cache, generate trending topics
        # For demo purposes, we'll search for some popular telecom-related hashtags
        demo_hashtags = ["#5G", "#Nokia", "#IoT", "#AI", "#Technology"]
        
        all_tweets = []
        
        async with twitter_service:
            await twitter_service.connect()
            
            for hashtag in demo_hashtags:
                try:
                    tweets = await twitter_service.search_tweets_by_hashtags(
                        hashtags=[hashtag],
                        max_results=20,
                        correlation_id=correlation_id
                    )
                    all_tweets.extend(tweets)
                except Exception as e:
                    logger.warning(f"Failed to fetch tweets for {hashtag}", error=str(e))
        
        if not all_tweets:
            logger.warning("No tweets found for trending analysis", correlation_id=correlation_id)
            return TrendingResponse(
                trending=[],
                cache_status="miss",
                total_topics=0
            )
        
        # Analyze tweets and extract trending topics
        analyzed_tweets = trend_analyzer.analyze_tweets(all_tweets, correlation_id)
        trending_topics = trend_analyzer.extract_trending_topics(
            analyzed_tweets, 
            max_topics=max_topics, 
            correlation_id=correlation_id
        )
        
        # Cache the results
        async with get_cache() as cache:
            await cache.set_trending_topics(trending_topics, correlation_id)
        
        background_tasks.add_task(track_request_metrics, start_time)
        
        logger.info(
            "Trending topics generated",
            topic_count=len(trending_topics),
            telecom_topics=sum(1 for t in trending_topics if t.is_telecom_related),
            correlation_id=correlation_id
        )
        
        return TrendingResponse(
            trending=trending_topics,
            cache_status="miss",
            total_topics=len(trending_topics)
        )
        
    except Exception as e:
        logger.error("Unexpected error in trending topics", error=str(e), correlation_id=correlation_id)
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error="InternalServerError",
                message="Failed to retrieve trending topics",
                correlation_id=correlation_id
            ).dict()
        )


@router.get("/trending/telecom", response_model=TrendingResponse)
async def get_trending_telecom_topics(
    background_tasks: BackgroundTasks,
    max_topics: int = Query(default=10, ge=1, le=50, description="Maximum number of telecom trending topics"),
    correlation_id: str = Depends(get_correlation_id),
    authenticated: bool = Depends(verify_api_key)
):
    """
    Get trending topics specifically related to telecommunications.
    
    This endpoint focuses on telecom-specific keywords and trends,
    providing insights into the telecommunications industry discourse.
    """
    start_time = time.time()
    
    logger.info("Telecom trending topics request received", max_topics=max_topics, correlation_id=correlation_id)
    
    try:
        # Check cache first
        async with get_cache() as cache:
            cached_topics = await cache.get_trending_telecom_topics(correlation_id)
            
            if cached_topics:
                logger.info("Serving telecom trending topics from cache", correlation_id=correlation_id)
                
                # Convert cached data back to TrendingTopic objects
                topics = [TrendingTopic(**topic_data) for topic_data in cached_topics[:max_topics]]
                
                background_tasks.add_task(track_request_metrics, start_time)
                
                return TrendingResponse(
                    trending=topics,
                    cache_status="hit",
                    total_topics=len(topics)
                )
        
        # Get general trending topics first
        general_trending_response = await get_trending_topics(
            background_tasks, 
            max_topics=50,  # Get more to filter from
            correlation_id=correlation_id,
            authenticated=authenticated
        )
        
        # Filter for telecom-related topics
        telecom_topics = trend_analyzer.filter_telecom_topics(
            general_trending_response.trending,
            min_telecom_score=0.1
        )[:max_topics]
        
        # Cache the telecom-specific results
        async with get_cache() as cache:
            await cache.set_trending_telecom_topics(telecom_topics, correlation_id)
        
        background_tasks.add_task(track_request_metrics, start_time)
        
        logger.info(
            "Telecom trending topics generated",
            topic_count=len(telecom_topics),
            correlation_id=correlation_id
        )
        
        return TrendingResponse(
            trending=telecom_topics,
            cache_status="miss" if general_trending_response.cache_status == "miss" else "processed",
            total_topics=len(telecom_topics)
        )
        
    except Exception as e:
        logger.error("Unexpected error in telecom trending topics", error=str(e), correlation_id=correlation_id)
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error="InternalServerError",
                message="Failed to retrieve telecom trending topics",
                correlation_id=correlation_id
            ).dict()
        )


@router.get("/health", response_model=HealthStatus)
async def health_check(correlation_id: str = Depends(get_correlation_id)):
    """
    Health check endpoint for service monitoring.
    
    Returns the current health status of the service and its dependencies.
    """
    logger.debug("Health check requested", correlation_id=correlation_id)
    
    uptime = time.time() - service_start_time
    dependencies = {}
    
    # Check Twitter API health
    try:
        async with twitter_service:
            await twitter_service.connect()
            twitter_health = await twitter_service.health_check(correlation_id)
            dependencies["twitter_api"] = twitter_health["status"]
    except Exception:
        dependencies["twitter_api"] = "unhealthy"
    
    # Check cache health
    try:
        async with get_cache() as cache:
            cache_health = await cache.health_check()
            dependencies["redis_cache"] = cache_health["status"]
    except Exception:
        dependencies["redis_cache"] = "unhealthy"
    
    # Determine overall status
    overall_status = "healthy" if all(
        status == "healthy" for status in dependencies.values()
    ) else "degraded"
    
    return HealthStatus(
        status=overall_status,
        version=settings.api_version,
        dependencies=dependencies,
        uptime_seconds=uptime
    )


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    correlation_id: str = Depends(get_correlation_id),
    authenticated: bool = Depends(verify_api_key)
):
    """
    Service metrics endpoint for monitoring and observability.
    
    Returns various metrics about service performance and usage.
    """
    logger.debug("Metrics requested", correlation_id=correlation_id)
    
    # Calculate request metrics
    requests_per_minute = 0
    avg_response_time = 0
    
    if request_times:
        avg_response_time = sum(request_times) / len(request_times)
        
        # Calculate requests per minute based on service uptime
        uptime_minutes = (time.time() - service_start_time) / 60
        if uptime_minutes > 0:
            requests_per_minute = request_count / uptime_minutes
    
    # Get cache statistics
    cache_hit_rate = 0.0
    try:
        async with get_cache() as cache:
            cache_stats = await cache.get_cache_stats()
            hits = cache_stats.get("keyspace_hits", 0)
            misses = cache_stats.get("keyspace_misses", 0)
            if hits + misses > 0:
                cache_hit_rate = hits / (hits + misses)
    except Exception:
        pass
    
    # Get Twitter API rate limit info
    twitter_calls_remaining = 0
    try:
        twitter_calls_remaining = twitter_service.rate_limiter.remaining_requests
    except Exception:
        pass
    
    # Get system metrics
    memory_usage = psutil.virtual_memory().used / (1024 * 1024)  # MB
    cpu_usage = psutil.cpu_percent()
    
    return MetricsResponse(
        requests_total=request_count,
        requests_per_minute=requests_per_minute,
        cache_hit_rate=cache_hit_rate,
        average_response_time_ms=avg_response_time,
        twitter_api_calls_remaining=twitter_calls_remaining,
        active_connections=1,  # Simplified
        memory_usage_mb=memory_usage,
        cpu_usage_percent=cpu_usage
    )
