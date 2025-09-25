"""FastAPI application entrypoint for Trending News Feed Microservice."""
import time
import logging
import asyncio
import contextlib
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from .config import settings
from .api.routes import router
from .services.news_service import news_service

logger = logging.getLogger("news-ms")
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO), format='%(asctime)s %(levelname)s %(message)s')
service_start = time.time()

async def background_refresher():
    while True:
        await asyncio.sleep(settings.news_refresh_interval_seconds)
        if settings.enable_background_refresh:
            news_service.generate_dataset(settings.news_dataset_size)
            logger.info("Background dataset refresh complete")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting News Microservice v%s", settings.api_version)
    news_service.ensure_dataset()
    task = asyncio.create_task(background_refresher()) if settings.enable_background_refresh else None
    yield
    if task:
        task.cancel()
        with contextlib.suppress(Exception):
            await task

app = FastAPI(title=settings.api_title, version=settings.api_version, docs_url="/docs", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])

@app.middleware('http')
async def add_correlation_and_log(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except Exception as e:
        logger.exception("Unhandled error")
        return JSONResponse(status_code=500, content={"error":"InternalServerError","message":str(e) if settings.is_development else "Internal error"})

app.include_router(router)

@app.get('/')
async def root():
    return {"service":"Trending News Feed Microservice","version":settings.api_version, "docs":"/docs", "web":"/web"}

@app.get('/web')
async def web_index():
    return FileResponse('app/web/index.html')

# Static file mount alternative (simple): serve js & css via routes
@app.get('/web/app.js')
async def web_js():
    return FileResponse('app/web/app.js')

@app.get('/web/styles.css')
async def web_css():
    return FileResponse('app/web/styles.css')

if __name__ == '__main__':
    import uvicorn
    uvicorn.run('app.main:app', host='0.0.0.0', port=settings.port, reload=settings.is_development)
