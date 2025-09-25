"""API routes for Trending News Feed Microservice."""
import time
import uuid
from fastapi import APIRouter, Query, HTTPException, Depends
from fastapi.encoders import jsonable_encoder
from typing import Optional
from ..config import settings
from ..models import (
    ArticleListResponse, SingleArticleResponse, MetaResponse, TrendingArticlesResponse,
    HealthResponse, MetricsResponse, ErrorResponse
)
from ..services.news_service import news_service
from ..services.external_providers import aggregate_external
from ..services.cache_service import cache

router = APIRouter(prefix=settings.api_prefix)

request_count = 0
request_latencies = []
service_start = time.time()
articles_served = 0

async def correlation_id_dep() -> str:
    return str(uuid.uuid4())

def track(start: float):
    global request_count, request_latencies
    request_count += 1
    request_latencies.append((time.time()-start)*1000)
    if len(request_latencies) > 500:
        del request_latencies[: len(request_latencies)-500]

@router.get('/news', response_model=ArticleListResponse)
async def list_news(
    category: Optional[str] = None,
    region: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    correlation_id: str = Depends(correlation_id_dep)
):
    start = time.time()
    cache_key = f"list:{category}:{region}:{q}:{limit}:{offset}"
    cached = await cache.get(cache_key)
    if cached:
        track(start)
        return ArticleListResponse(**cached, cached=True)
    data = news_service.list_articles(category=category, region=region, q=q, limit=limit, offset=offset)
    resp = ArticleListResponse(articles=data, total=len(data), limit=limit, offset=offset)
    await cache.set(cache_key, resp.model_dump())
    track(start)
    global articles_served
    articles_served += len(data)
    return resp

@router.get('/news/trending', response_model=TrendingArticlesResponse)
async def trending(top: int = Query(10, ge=1, le=50), external: bool = Query(False, description="Include external sources if enabled")):
    cache_key = f"trending:{top}:{int(external)}"
    cached = await cache.get(cache_key)
    if cached:
        return TrendingArticlesResponse(**cached)
    internal = news_service.trending(top)
    combined = internal
    if external:
        ext = await aggregate_external(settings.external_max_articles)
        if ext:
            combined = sorted((internal + ext), key=lambda a: a.trending_score, reverse=True)[:top]
    arts = combined
    resp = TrendingArticlesResponse(articles=arts, cache_status='miss')
    await cache.set(cache_key, jsonable_encoder(resp))
    return resp

@router.get('/news/{article_id}', response_model=SingleArticleResponse)
async def get_article(article_id: str, correlation_id: str = Depends(correlation_id_dep)):
    # prevent reserved keyword clash
    if article_id == 'trending':
        raise HTTPException(status_code=404, detail={'error':'Reserved','message':'Use /news/trending endpoint'})
    start = time.time()
    cache_key = f"article:{article_id}"
    cached = await cache.get(cache_key)
    if cached:
        track(start)
        return SingleArticleResponse(**cached)
    art = news_service.get(article_id)
    if not art:
        err = ErrorResponse(error='NotFound', message='Article not found', correlation_id=correlation_id)
        raise HTTPException(status_code=404, detail=jsonable_encoder(err))
    resp = SingleArticleResponse(article=art)
    await cache.set(cache_key, resp.model_dump())
    track(start)
    return resp

@router.get('/news/search', response_model=ArticleListResponse)
async def search_articles(q: str, limit: int = Query(50, ge=1, le=100), correlation_id: str = Depends(correlation_id_dep)):
    start = time.time()
    cache_key = f"search:{q}:{limit}"
    cached = await cache.get(cache_key)
    if cached:
        track(start)
        return ArticleListResponse(**cached, cached=True)
    data = news_service.list_articles(q=q, limit=limit)
    resp = ArticleListResponse(articles=data, total=len(data), limit=limit, offset=0)
    await cache.set(cache_key, resp.model_dump())
    track(start)
    return resp

@router.get('/news/categories')
async def categories():
    return news_service.meta()['categories']

@router.get('/news/regions')
async def regions():
    return news_service.meta()['regions']

@router.get('/news/sources')
async def sources():
    return news_service.meta()['sources']

@router.get('/news/meta', response_model=MetaResponse)
async def meta():
    meta = news_service.meta()
    return MetaResponse(**meta, total_articles=len(news_service.articles))

@router.post('/news/refresh')
async def refresh_dataset():
    news_service.generate_dataset(settings.news_dataset_size)
    await cache.clear()
    return {"status":"refreshed","total":len(news_service.articles)}


@router.get('/health', response_model=HealthResponse)
async def health():
    uptime = time.time() - service_start
    news_service.ensure_dataset()
    return HealthResponse(status='healthy', uptime_seconds=uptime, version=settings.api_version, dataset_size=len(news_service.articles))

@router.get('/metrics', response_model=MetricsResponse)
async def metrics():
    avg = (sum(request_latencies)/len(request_latencies)) if request_latencies else 0
    s = cache.stats()
    return MetricsResponse(
        requests_total=request_count,
        average_latency_ms=round(avg,2),
        cache_hit_rate=s['hit_rate'],
        articles_served=articles_served
    )
