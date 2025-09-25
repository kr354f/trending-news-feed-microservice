"""External news provider interfaces and implementations.

All external calls are optional and gracefully degrade if disabled or errors occur.
"""
from __future__ import annotations
import httpx
from dataclasses import dataclass
from typing import List, Protocol
from datetime import datetime, timezone
from .news_service import Article, news_service
from ..config import settings

class ExternalProvider(Protocol):
    name: str
    async def fetch(self, client: httpx.AsyncClient, limit: int) -> List[Article]: ...

@dataclass
class NewsAPIProvider:
    name: str = "newsapi"
    endpoint: str = "https://newsapi.org/v2/top-headlines"

    async def fetch(self, client: httpx.AsyncClient, limit: int) -> List[Article]:
        if not settings.newsapi_key:
            return []
        params = {"apiKey": settings.newsapi_key, "pageSize": min(limit, 50), "language": "en"}
        try:
            r = await client.get(self.endpoint, params=params, timeout=settings.external_request_timeout)
            r.raise_for_status()
            data = r.json().get("articles", [])
        except Exception:
            return []
        articles: List[Article] = []
        for idx, a in enumerate(data[:limit]):
            published = a.get("publishedAt")
            try:
                published_dt = datetime.fromisoformat(published.replace("Z", "+00:00")) if published else datetime.now(timezone.utc)
            except Exception:
                published_dt = datetime.now(timezone.utc)
            articles.append(Article(
                id=f"EXTN{idx:04d}",
                title=a.get("title") or "(no title)",
                summary=a.get("description") or "",
                content=a.get("content") or (a.get("description") or ""),
                category=a.get("source",{}).get("name") or "General",
                region="Global",
                source="NewsAPI",
                author=a.get("author") or "Unknown",
                published_at=published_dt,
                trending_score=0.5,
                keywords=[]
            ))
        return articles

# Future providers could be added here (Guardian, etc.)

async def aggregate_external(limit: int) -> List[Article]:
    if not settings.enable_external_sources:
        return []
    providers: List[ExternalProvider] = [NewsAPIProvider()]
    results: List[Article] = []
    async with httpx.AsyncClient() as client:
        for p in providers:
            fetched = await p.fetch(client, limit)
            results.extend(fetched)
    # De-duplicate by title
    seen = set()
    deduped: List[Article] = []
    for a in results:
        if a.title in seen:
            continue
        seen.add(a.title)
        deduped.append(a)
    return deduped[:limit]
