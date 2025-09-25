# Trending News Feed Microservice (Mock / Optional External Aggregation)

A self-contained FastAPI microservice that serves a curated, mock-based trending news feed with categories & regions.
Now optionally supports external news aggregation (e.g., NewsAPI) when API keys are provided. Defaults remain 100% offline & deterministic for Killercoda/demo use.

## Features
- REST API with FastAPI
- Mock dataset generation (deterministic & refreshable)
- Categories, regions, sources metadata
- Search & filter endpoints
- Simple trending score algorithm
- In-memory async cache with TTL
- Optional external sources aggregation (`/news/trending?external=true`)
- Web UI (vanilla JS) for quick demos
- Health & metrics endpoints
- Docker & Killercoda optimized lightweight image
- Pytest tests for core services & API

## Quick Start
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8080
```
Open: http://localhost:8080/web

## API Overview
Base path: `/api/v1`

| Method | Path | Description |
|--------|------|-------------|
| GET | /news | List articles (filters, pagination) |
| GET | /news/{article_id} | Get single article |
| GET | /news/search | Text search across title & summary |
| GET | /news/categories | List categories |
| GET | /news/regions | List regions |
| GET | /news/sources | List sources |
| GET | /news/meta | All metadata bundle |
| POST | /news/refresh | Regenerate mock dataset |
| GET | /news/trending | Top trending articles (add `external=true` to merge external if enabled) |
| GET | /health | Service health |
| GET | /metrics | Basic metrics |

Detailed schema served at `/docs`.

## Docker
```bash
docker build -t trending-news .
docker run -p 8080:8080 trending-news
```

## Environment Variables
| Name | Default | Purpose |
|------|---------|---------|
| NEWS_REFRESH_INTERVAL_SECONDS | 300 | Background auto-refresh interval |
| NEWS_DATASET_SIZE | 120 | Number of mock articles generated |
| LOG_LEVEL | INFO | Logging level |
| CACHE_TTL_SECONDS | 120 | Default cache TTL |
| PORT | 8080 | Service port |
| ENABLE_EXTERNAL_SOURCES | false | Enable external aggregation layer |
| NEWSAPI_KEY | - | API key for NewsAPI (optional) |
| GUARDIAN_API_KEY | - | Future Guardian provider key (unused placeholder) |
| EXTERNAL_REQUEST_TIMEOUT | 5 | Timeout (seconds) for provider calls |
| EXTERNAL_MAX_ARTICLES | 30 | Max articles fetched per external aggregation cycle |

## Testing
```bash
pytest -q
```

## Killercoda Notes
- Works fully offline by default (no external calls unless `ENABLE_EXTERNAL_SOURCES=true`).
- Deterministic seed enables reproducible exercises
- Web UI + curl-friendly API
- Safe to show toggling external parameter even when disabled (falls back to internal data)

## License
MIT
