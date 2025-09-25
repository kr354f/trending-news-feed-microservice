import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings

client = TestClient(app)

def test_trending_external_flag_disabled():
    # ensure external disabled
    assert settings.enable_external_sources is False
    r1 = client.get('/api/v1/news/trending?top=5')
    r2 = client.get('/api/v1/news/trending?top=5&external=true')
    assert r1.status_code == 200
    assert r2.status_code == 200
    data1 = r1.json()['articles']
    data2 = r2.json()['articles']
    # Should be identical when external sources disabled
    assert [a['id'] for a in data1] == [a['id'] for a in data2]
