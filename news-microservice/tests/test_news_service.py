from app.services.news_service import news_service
from app.config import settings

def test_generate_dataset():
    news_service.generate_dataset(50)
    assert len(news_service.articles) == 50


def test_trending():
    news_service.generate_dataset(30)
    top = news_service.trending(5)
    assert len(top) == 5
    scores = [a.trending_score for a in top]
    assert scores == sorted(scores, reverse=True)
