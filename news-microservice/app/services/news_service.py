"""Mock news data generation and query service."""
import random
import string
import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
from ..config import settings
from ..models import Article

CATEGORIES = ["Technology","Finance","Sports","Health","Science","Politics","Entertainment"]
REGIONS = ["Global","North America","Europe","APAC","LATAM","Middle East & Africa"]
SOURCES = ["DailyWire","WorldJournal","OpenNews","InsightPress","GlobeWatch","DataPulse"]

KEYWORD_BANK = {
    "Technology": ["AI","cloud","quantum","robotics","5G","cybersecurity","blockchain","edge"],
    "Finance": ["markets","stocks","inflation","crypto","merger","IPO","regulation"],
    "Sports": ["championship","league","transfer","record","tournament","final"],
    "Health": ["vaccine","wellness","research","outbreak","therapy","mental health"],
    "Science": ["discovery","experiment","space","particle","genetics","climate"],
    "Politics": ["election","policy","diplomacy","treaty","reform","parliament"],
    "Entertainment": ["film","series","music","festival","celebrity","award"]
}

class NewsService:
    def __init__(self):
        self.articles: List[Article] = []
        self.last_refresh: Optional[datetime] = None
        self.random = random.Random(settings.deterministic_seed)
        self._id_counter = 0

    def _gen_id(self) -> str:
        self._id_counter += 1
        return f"A{self._id_counter:05d}"

    def generate_dataset(self, size: int):
        self.articles.clear()
        # Use timezone-aware UTC timestamps (utcnow deprecated in 3.12+)
        base_time = datetime.now(timezone.utc)
        for _ in range(size):
            category = self.random.choice(CATEGORIES)
            region = self.random.choice(REGIONS)
            source = self.random.choice(SOURCES)
            keywords = self.random.sample(KEYWORD_BANK[category], k=min(3, len(KEYWORD_BANK[category])))
            title = f"{category} update: {' '.join(self.random.sample(KEYWORD_BANK[category], k=1))} impacts {self.random.choice(['global','industry','markets','innovation','strategy'])}"
            summary = f"In the {category.lower()} sector, {keywords[0]} developments accelerate {self.random.choice(['adoption','growth','change','disruption'])}."
            content = summary + " This is mock content for demonstration purposes only."
            published_at = base_time - timedelta(minutes=self.random.randint(0, 720))
            score = self._compute_trending_score(published_at, keywords)
            author = self.random.choice(["Alex","Jordan","Sam","Taylor","Morgan","Riley"]) + " " + self.random.choice(["Lee","Patel","Garcia","Smith","Chen","Khan"])
            article = Article(
                id=self._gen_id(),
                title=title,
                summary=summary,
                content=content,
                category=category,
                region=region,
                source=source,
                author=author,
                published_at=published_at,
                trending_score=score,
                keywords=keywords
            )
            self.articles.append(article)
        self.last_refresh = datetime.now(timezone.utc)

    def _compute_trending_score(self, published_at: datetime, keywords: List[str]) -> float:
        age_hours = (datetime.now(timezone.utc) - published_at).total_seconds() / 3600
        recency_factor = max(0, 1 - (age_hours / 72))  # fade after 72h
        keyword_factor = min(len(keywords) / 5, 1)
        random_factor = self.random.uniform(0.2, 0.9)
        return round(min(1.0, 0.5*recency_factor + 0.3*keyword_factor + 0.2*random_factor), 3)

    def ensure_dataset(self):
        if not self.articles:
            self.generate_dataset(settings.news_dataset_size)

    def list_articles(self, *, category: Optional[str]=None, region: Optional[str]=None, q: Optional[str]=None, limit:int=50, offset:int=0) -> List[Article]:
        self.ensure_dataset()
        data = self.articles
        if category:
            data = [a for a in data if a.category == category]
        if region:
            data = [a for a in data if a.region == region]
        if q:
            ql = q.lower()
            data = [a for a in data if ql in a.title.lower() or ql in a.summary.lower()]
        return sorted(data, key=lambda a: a.trending_score, reverse=True)[offset:offset+limit]

    def get(self, article_id: str) -> Optional[Article]:
        self.ensure_dataset()
        return next((a for a in self.articles if a.id == article_id), None)

    def trending(self, top:int=10) -> List[Article]:
        self.ensure_dataset()
        return sorted(self.articles, key=lambda a: a.trending_score, reverse=True)[:top]

    def meta(self) -> Dict[str, List[str]]:
        self.ensure_dataset()
        return {
            "categories": CATEGORIES,
            "regions": REGIONS,
            "sources": SOURCES
        }

news_service = NewsService()
