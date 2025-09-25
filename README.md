<div align="center">

# Trending News Feed Microservice

Mock, deterministic, dependency‑optional (offline by default) news & trending feed API + minimal web UI.

FastAPI • Pydantic v2 • Async in‑memory cache • Optional external aggregation • Docker • Pytest

</div>

> Detailed REST API reference now available at `news-microservice/docs/API.md` (human-friendly) plus live Swagger at `/docs` when the service is running.

## ✨ What is this?
A self‑contained microservice that generates a realistic mock dataset of news articles (categories, regions, sources) and exposes:
* REST API (`/api/v1/...`)
* Deterministic dataset & trending ranking
* Search, filter, metadata, refresh endpoints
* In‑memory async TTL cache with stats
* Background auto‑refresh (optional)
* Optional external sources aggregation (`/news/trending?external=true`) – graceful fallback if disabled
* Simple vanilla JS web UI (`/web`)
* Health + metrics endpoints (demo observability)

No external APIs or keys required — ideal for sandboxes, workshops, Killercoda, or interview demos. Enable external providers only when you set API keys.

## 🗂 Project Layout
```
news-microservice/
	app/
		api/routes.py        # All REST endpoints
		services/
			news_service.py    # Dataset + trending logic
			cache_service.py   # Async TTL cache
		config.py            # Settings (env driven)
		models.py            # Pydantic models / schemas
		main.py              # App factory, lifespan, static web
		web/                 # index.html, app.js, styles.css
	tests/                 # Pytest: service + API tests
	requirements.txt
	Dockerfile
	docker-compose.yml
```

## 🚀 Quick Start (Local)
```bash
python -m venv .venv && source .venv/bin/activate  # (PowerShell: .venv\Scripts\Activate.ps1)
pip install -r news-microservice/requirements.txt
uvicorn app.main:app --app-dir news-microservice --port 8080 --reload
```
Open: http://localhost:8080/web  (UI)  |  http://localhost:8080/docs (Swagger)

## 🧪 Run Tests
```bash
cd news-microservice
pytest -q
```

## 🧩 API Endpoints (Base: `/api/v1`)
| Method | Path | Purpose |
|--------|------|---------|
| GET | /news | List articles (filters: category, region, source, limit, offset) |
| GET | /news/trending | Top trending articles (score & recency) |
| GET | /news/{article_id} | Single article detail |
| GET | /news/search | Text search (title + summary) |
| GET | /news/categories | List category names |
| GET | /news/regions | List regions |
| GET | /news/sources | List sources |
| GET | /news/meta | Bundled metadata summary |
| POST | /news/refresh | Regenerate dataset immediately |
| GET | /health | Liveness + dataset stats |
| GET | /metrics | Cache + request metrics (demo) |

Swagger/OpenAPI: `/docs` — ReDoc: `/redoc`.

## 🛠 Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| API_TITLE | Trending News Feed Microservice | API metadata title |
| API_VERSION | 1.0.0 | API version string |
| API_PREFIX | /api/v1 | Base path prefix |
| ENVIRONMENT | development | Mode flag (affects logging) |
| LOG_LEVEL | INFO | Logging verbosity |
| PORT | 8080 | Bind port |
| NEWS_DATASET_SIZE | 120 | Number of articles generated per refresh |
| NEWS_REFRESH_INTERVAL_SECONDS | 300 | Background auto-refresh period |
| CACHE_TTL_SECONDS | 120 | Default cache expiry (seconds) |
| NEWS_SEED | 42 | Deterministic RNG seed |
| ENABLE_BG_REFRESH | true | Toggle background refresh task |
| ENABLE_EXTERNAL_SOURCES | false | Enable external aggregation layer |
| NEWSAPI_KEY | - | NewsAPI key (optional) |
| GUARDIAN_API_KEY | - | Placeholder for future provider |
| EXTERNAL_REQUEST_TIMEOUT | 5 | Timeout (seconds) for provider calls |
| EXTERNAL_MAX_ARTICLES | 30 | Max articles fetched per aggregation cycle |

## 🌐 External Aggregation (Optional)
Passing `external=true` to `/api/v1/news/trending` merges in external provider articles (currently NewsAPI) when `ENABLE_EXTERNAL_SOURCES=true` and a valid `NEWSAPI_KEY` is present. If disabled or any error occurs, the service silently falls back to internal mock data — keeping demos deterministic.

Future providers (Guardian, etc.) can be added via new classes in `app/services/external_providers.py`.

## 🧮 Caching Strategy
Lightweight async in‑memory TTL cache (no Redis) with per‑key expiry and stats: hits, misses, sets, evictions. Suitable for demos; swap with Redis easily if needed.

## 🧠 Trending Score (Simplified)
Combines recency decay + keyword variety. Recomputed on dataset generation; endpoint returns top N (default 10). Deterministic under fixed seed for reproducible labs.

## 🐳 Docker Usage
```bash
cd news-microservice
docker build -t trending-news .
docker run -p 8080:8080 trending-news
```
Compose (single service example):
```bash
docker compose up --build
```

## 🔄 Background Refresh
If `ENABLE_BG_REFRESH=true`, a lifespan task regenerates the dataset every `NEWS_REFRESH_INTERVAL_SECONDS`. Manual trigger: `POST /api/v1/news/refresh`.

## 🩺 Health & Metrics
* `/api/v1/health` – dataset size, uptime marker
* `/api/v1/metrics` – cache stats + request counters (in‑process, reset on restart)

## 🌐 Web UI
Served at `/web` (static). Uses fetch APIs; no build step or framework. Great for quick live demos.

## 🔍 Testing Focus
Tests cover:
* Deterministic dataset + ordering of trending
* Core endpoint success paths (list, refresh, trending)
Extend easily with error cases (invalid IDs, filters) if needed.

## 🪜 Extending Ideas
* Replace in‑memory cache with Redis or Redis JSON
* Add pagination metadata (total count)
* Add auth / API keys / rate limiting stub
* Export Prometheus metrics
* CI workflow (GitHub Actions) + pre‑commit hooks
* Switch to timezone‑aware datetimes (`datetime.now(UTC)`) to silence warnings
* Add more external providers + weighting logic
* Provide OpenAPI client generation examples

## ⚖ License
MIT

## ✅ Status
Stable demo baseline. No external dependencies. Safe for sandbox environments.

---
Feel free to open issues / extend. Designed to be read & understood in minutes. If using externally aggregated data, remember results become non‑deterministic.
