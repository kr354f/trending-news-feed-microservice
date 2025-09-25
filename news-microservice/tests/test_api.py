from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root():
    r = client.get('/')
    assert r.status_code == 200
    assert 'service' in r.json()

def test_list_news():
    r = client.get('/api/v1/news?limit=5')
    assert r.status_code == 200
    data = r.json()
    assert 'articles' in data
    assert len(data['articles']) <= 5

def test_trending():
    r = client.get('/api/v1/news/trending?top=5')
    assert r.status_code == 200
    data = r.json()
    assert 'articles' in data


def test_refresh():
    r = client.post('/api/v1/news/refresh')
    assert r.status_code == 200
    assert r.json()['status'] == 'refreshed'
