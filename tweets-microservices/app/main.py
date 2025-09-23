"""Main FastAPI application with middleware, exception handling, and lifecycle management."""

import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any
import structlog
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .api.routes import router
from .services.twitter_service import twitter_service
from .services.cache_service import cache_service
from .models import ErrorResponse


# Configure structured logging
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(structlog.stdlib, settings.log_level.upper(), structlog.INFO)
    ),
    logger_factory=structlog.WriteLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle - startup and shutdown."""
    logger.info("Starting Trending Tweets Microservice", version=settings.api_version)
    
    # Startup
    try:
        # Connect to services
        await cache_service.connect()
        logger.info("Cache service connected")
        
        await twitter_service.connect()
        logger.info("Twitter service connected")
        
        # Start background tasks if enabled
        if settings.enable_background_cache_warming:
            logger.info("Background cache warming enabled")
            # Here you could start background tasks for cache warming
        
        logger.info("Service startup completed successfully")
        
    except Exception as e:
        logger.error("Failed to start service", error=str(e))
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Trending Tweets Microservice")
    try:
        await twitter_service.disconnect()
        await cache_service.disconnect()
        logger.info("Service shutdown completed successfully")
    except Exception as e:
        logger.warning("Error during shutdown", error=str(e))


# Create FastAPI application
app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description="""
    # Trending Tweets Microservice
    
    A production-ready microservice for analyzing trending tweets with a focus on telecommunications industry keywords.
    
    ## Key Features
    
    - **Tweet Search**: Search tweets by hashtags or keywords with language filtering
    - **Trend Analysis**: Analyze tweet engagement and extract trending topics
    - **Telecom Focus**: Special analysis for telecommunications industry keywords
    - **Caching**: Redis-based caching for improved performance
    - **Rate Limiting**: Twitter API compliant rate limiting
    - **Monitoring**: Health checks and metrics endpoints
    - **Security**: Optional API key authentication
    
    ## Telecom Keywords
    
    The service provides enhanced analysis for telecommunications-related content, including:
    - 5G, Nokia, eMBB, URLLC, mMTC, RAN, Core Network
    - Network Slicing, Edge Computing, IoT, Private Networks
    - Spectrum, Baseband, Antenna, Cell Tower, LTE, 4G
    - And many more telecommunications industry terms
    
    ## Authentication
    
    If API key authentication is enabled, include your API key in the Authorization header:
    ```
    Authorization: Bearer your_api_key_here
    ```
    """,
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
    openapi_url="/openapi.json" if settings.is_development else None,
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_hosts
)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log all requests with structured logging."""
    start_time = time.time()
    
    # Generate correlation ID if not present
    correlation_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
    
    # Add correlation ID to request state
    request.state.correlation_id = correlation_id
    
    # Log request
    logger.info(
        "Request started",
        method=request.method,
        url=str(request.url),
        user_agent=request.headers.get("user-agent"),
        correlation_id=correlation_id
    )
    
    # Process request
    try:
        response = await call_next(request)
        
        # Calculate duration
        duration = time.time() - start_time
        
        # Log response
        logger.info(
            "Request completed",
            method=request.method,
            url=str(request.url),
            status_code=response.status_code,
            duration_ms=round(duration * 1000, 2),
            correlation_id=correlation_id
        )
        
        # Add correlation ID to response headers
        response.headers["x-correlation-id"] = correlation_id
        
        return response
        
    except Exception as e:
        duration = time.time() - start_time
        
        logger.error(
            "Request failed",
            method=request.method,
            url=str(request.url),
            error=str(e),
            duration_ms=round(duration * 1000, 2),
            correlation_id=correlation_id
        )
        raise


@app.middleware("http")
async def rate_limiting_middleware(request: Request, call_next):
    """Basic rate limiting middleware."""
    if not hasattr(app.state, "rate_limiter"):
        app.state.rate_limiter = {}
    
    client_ip = request.client.host
    current_time = time.time()
    
    # Simple sliding window rate limiting
    if client_ip not in app.state.rate_limiter:
        app.state.rate_limiter[client_ip] = []
    
    # Clean old requests (older than 1 minute)
    app.state.rate_limiter[client_ip] = [
        req_time for req_time in app.state.rate_limiter[client_ip]
        if current_time - req_time < 60
    ]
    
    # Check rate limit
    if len(app.state.rate_limiter[client_ip]) >= settings.api_rate_limit_per_minute:
        logger.warning(
            "Rate limit exceeded",
            client_ip=client_ip,
            requests_count=len(app.state.rate_limiter[client_ip])
        )
        return JSONResponse(
            status_code=429,
            content=ErrorResponse(
                error="RateLimitExceeded",
                message="Rate limit exceeded. Please try again later.",
                correlation_id=getattr(request.state, "correlation_id", str(uuid.uuid4()))
            ).dict()
        )
    
    # Add current request to limiter
    app.state.rate_limiter[client_ip].append(current_time)
    
    return await call_next(request)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with structured error responses."""
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    
    logger.warning(
        "HTTP exception",
        status_code=exc.status_code,
        detail=exc.detail,
        correlation_id=correlation_id
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error="HTTPException",
            message=str(exc.detail),
            correlation_id=correlation_id
        ).dict(),
        headers={"x-correlation-id": correlation_id}
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors."""
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    
    logger.warning(
        "Validation error",
        errors=exc.errors(),
        correlation_id=correlation_id
    )
    
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            error="ValidationError",
            message="Request validation failed",
            details={"validation_errors": exc.errors()},
            correlation_id=correlation_id
        ).dict(),
        headers={"x-correlation-id": correlation_id}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    
    logger.error(
        "Unexpected exception",
        error=str(exc),
        type=type(exc).__name__,
        correlation_id=correlation_id,
        exc_info=True
    )
    
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="InternalServerError",
            message="An unexpected error occurred" if settings.is_production else str(exc),
            correlation_id=correlation_id
        ).dict(),
        headers={"x-correlation-id": correlation_id}
    )


# Include routes
app.include_router(router)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "Trending Tweets Microservice",
        "version": settings.api_version,
        "description": "A microservice for analyzing trending tweets with telecom focus",
        "docs_url": "/docs" if settings.is_development else None,
        "health_url": f"{settings.api_prefix}/health",
        "metrics_url": f"{settings.api_prefix}/metrics"
    }


# Additional utility endpoints
@app.get("/favicon.ico")
async def favicon():
    """Return a simple response for favicon requests."""
    return JSONResponse(status_code=204, content=None)


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
        access_log=True
    )
