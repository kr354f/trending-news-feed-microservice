# Trending News Feed Microservice – API Documentation

Project: Problem Statement 8 - Trending News Feed Microservice
Version: 1.0.0
Date: September 25, 2025

## Table of Contents
1. Overview
2. Base URLs
3. Authentication
4. Data Models
5. API Endpoints
6. Response Formats
7. Error Handling
8. Usage Examples
9. Integration Guidelines
10. Deployment Information

## Overview

The Trending News Feed Microservice provides RESTful API endpoints for accessing curated and trending news articles from various sources. The service aggregates content categorized by topics and regions, implementing intelligent trending algorithms and caching mechanisms for optimal performance.

### Key Features
- RESTful API for news article retrieval
- Trending score calculation and ranking
- Category and region-based filtering
- Real-time health monitoring
- Interactive API documentation (Swagger UI)
- Containerized deployment with Docker

## Base URLs

Environment          | Base URL                      | Status
---------------------|-------------------------------|-------------
Production           | https://{your-domain}/        | Configurable
Local Development    | http://localhost:8080         | Default
Docker Container     | http://{container-ip}:8080    | Port 8080
Kubernetes          | http://{service-name}:8080    | ClusterIP

### URL Structure
{BASE_URL}/api/v1/{endpoint}

### Documentation Access
{BASE_URL}/docs          # Interactive Swagger UI
{BASE_URL}/redoc         # ReDoc documentation
{BASE_URL}/openapi.json  # OpenAPI specification

## Authentication

Current: No authentication required (demo environment)
Future: API key authentication planned for production deployment

curl -X GET "{BASE_URL}/api/v1/health"

## Data Models

### Article Model
{
  "id": "string",              // Unique article identifier
  "title": "string",           // Article headline
  "summary": "string",         // Brief summary (150-300 chars)
  "content": "string",         // Full article content
  "category": "string",        // News category
  "region": "string",          // Geographic region
  "source": "string",          // News source name
  "author": "string",          // Author name
  "published_at": "datetime",  // ISO 8601 timestamp
  "trending_score": "float",   // Score between 0.0-1.0
  "keywords": ["string"]       // Extracted keywords array
}

### Health Status Model
{
  "status": "string",          // "healthy" | "degraded" | "down"
  "uptime_seconds": "float",   // Service uptime in seconds
  "version": "string",         // Service version
  "dataset_size": "integer"    // Number of articles in dataset
}

## API Endpoints

### Health & Status Endpoints

#### GET /api/v1/health
Purpose: Service health check and status monitoring
Parameters: None

Response: 200 OK
{
  "status": "healthy",
  "uptime_seconds": 3600.5,
  "version": "1.0.0",
  "dataset_size": 120
}

Usage:
curl -X GET "{BASE_URL}/api/v1/health"

### News Content Endpoints

#### GET /api/v1/news
Purpose: Retrieve list of news articles with optional filtering

Parameters:
Parameter | Type    | Required | Default | Description
----------|---------|----------|---------|------------------
limit     | integer | No       | 50      | Maximum articles to return
offset    | integer | No       | 0       | Pagination offset
category  | string  | No       | -       | Filter by category
region    | string  | No       | -       | Filter by region

Response: 200 OK
{
  "articles": [
    {
      "id": "A00297",
      "title": "Technology breakthrough accelerates innovation",
      "summary": "Recent developments in AI and cloud computing...",
      "category": "technology",
      "region": "europe",
      "trending_score": 0.85
    }
  ],
  "total": 120,
  "limit": 50,
  "offset": 0
}

Usage Examples:
# Basic article list
curl -X GET "{BASE_URL}/api/v1/news"

# Limited results
curl -X GET "{BASE_URL}/api/v1/news?limit=10"

# With pagination
curl -X GET "{BASE_URL}/api/v1/news?limit=20&offset=40"

#### GET /api/v1/news/trending
Purpose: Retrieve articles ranked by trending score

Parameters:
Parameter | Type    | Required | Default | Description
----------|---------|----------|---------|------------------
top       | integer | No       | 10      | Number of top articles
external  | boolean | No       | false   | Include external sources

Response: 200 OK
{
  "articles": [
    {
      "id": "A00150",
      "title": "Breaking: Major tech announcement",
      "trending_score": 0.95,
      "category": "technology"
    }
  ],
  "generated_at": "2025-09-25T11:30:00Z",
  "cache_status": "hit"
}

Usage:
curl -X GET "{BASE_URL}/api/v1/news/trending?top=5"

#### GET /api/v1/news/categories
Purpose: Get list of available article categories

Response: 200 OK
{
  "categories": [
    "technology",
    "business", 
    "sports",
    "entertainment",
    "health",
    "science"
  ]
}

Usage:
curl -X GET "{BASE_URL}/api/v1/news/categories"

#### GET /api/v1/news/regions
Purpose: Get list of available geographic regions

Response: 200 OK
{
  "regions": [
    "europe",
    "asia", 
    "americas",
    "africa",
    "oceania"
  ]
}

Usage:
curl -X GET "{BASE_URL}/api/v1/news/regions"

#### GET /api/v1/news/sources
Purpose: Get list of integrated news sources

Response: 200 OK
{
  "sources": [
    "OpenNews",
    "DataPulse",
    "GlobalTech",
    "BusinessWire"
  ]
}

Usage:
curl -X GET "{BASE_URL}/api/v1/news/sources"

## Response Formats

### Standard Response Structure
All API responses follow a consistent JSON format:

Successful Response (2xx):
{
  "data": { /* response data */ },
  "meta": {
    "timestamp": "2025-09-25T11:30:00Z",
    "cache": "hit|miss"
  }
}

Error Response (4xx/5xx):
{
  "error": {
    "type": "ValidationError",
    "message": "Invalid parameter value",
    "details": "The 'limit' parameter must be between 1 and 100",
    "timestamp": "2025-09-25T11:30:00Z"
  }
}

## Error Handling

### HTTP Status Codes
Code | Description           | Usage
-----|----------------------|------------------------
200  | OK                   | Successful request
400  | Bad Request          | Invalid parameters
404  | Not Found            | Resource doesn't exist
422  | Unprocessable Entity | Validation error
500  | Internal Server Error| Service error
503  | Service Unavailable  | Temporary unavailability

### Common Error Scenarios
# Invalid parameter
GET {BASE_URL}/api/v1/news?limit=invalid
# Response: 422 Unprocessable Entity

# Resource not found  
GET {BASE_URL}/api/v1/news/INVALID_ID
# Response: 404 Not Found

# Server error (parameter conflict in demo)
GET {BASE_URL}/api/v1/news?category=tech&region=eu&limit=50&offset=0
# Response: 500 Internal Server Error

## Usage Examples

### Basic Integration Pattern
// JavaScript example
const baseUrl = 'http://localhost:8080/api/v1'; // Replace with your BASE_URL

// Health check
const healthCheck = async () => {
  const response = await fetch(`${baseUrl}/health`);
  return response.json();
};

// Get trending articles
const getTrendingNews = async (limit = 10) => {
  const response = await fetch(`${baseUrl}/news/trending?top=${limit}`);
  return response.json();
};

// Get articles by category
const getNewsByCategory = async (category, limit = 20) => {
  const response = await fetch(`${baseUrl}/news?category=${category}&limit=${limit}`);
  return response.json();
};

### Python Integration Example
import requests

# Configure your base URL
BASE_URL = "http://localhost:8080/api/v1"  # Replace with your deployment URL

def get_health():
    """Get service health status."""
    response = requests.get(f"{BASE_URL}/health")
    return response.json()

def get_trending_news(top=10):
    """Get trending news articles."""
    response = requests.get(f"{BASE_URL}/news/trending", params={"top": top})
    return response.json()

def get_news_by_region(region, limit=20):
    """Get news filtered by region."""
    params = {"region": region, "limit": limit}
    response = requests.get(f"{BASE_URL}/news", params=params)
    return response.json()

### cURL Examples Template
# Set your base URL
export BASE_URL="http://localhost:8080"  # Replace with your deployment URL

# Health check
curl -X GET "${BASE_URL}/api/v1/health"

# Get all news
curl -X GET "${BASE_URL}/api/v1/news"

# Get trending news
curl -X GET "${BASE_URL}/api/v1/news/trending"

# Get categories
curl -X GET "${BASE_URL}/api/v1/news/categories"

## Integration Guidelines

### Best Practices
1. Health Monitoring: Implement regular health check calls (/api/v1/health)
2. Error Handling: Always handle HTTP error responses gracefully
3. Caching: Respect cache headers for optimal performance
4. Rate Limiting: Implement client-side rate limiting (recommended: 100 req/min)
5. Pagination: Use limit and offset parameters for large datasets

### Production Considerations
- Authentication: API keys will be required in production
- HTTPS: Always use HTTPS in production environments  
- Timeouts: Set appropriate client timeouts (recommended: 30s)
- Retry Logic: Implement exponential backoff for failed requests

## Deployment Information

### Service Configuration
- Framework: FastAPI 0.117.1
- Python Version: 3.11
- Port: 8080
- Health Check Endpoint: /api/v1/health
- Documentation: /docs (Swagger UI)

### Docker Deployment
# Dockerfile included in repository
FROM python:3.11-slim
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]

### Environment Variables
Variable                        | Required | Default | Description
-------------------------------|----------|---------|------------------
LOG_LEVEL                      | No       | INFO    | Logging level
NEWS_DATASET_SIZE              | No       | 120     | Mock dataset size
NEWS_REFRESH_INTERVAL_SECONDS  | No       | 300     | Data refresh interval

### Deployment Options
# Local development
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080

# Docker container
docker build -t trending-news .
docker run -p 8080:8080 trending-news

# Docker Compose
docker-compose up --build

# Kubernetes
kubectl apply -f kubernetes.yaml

## Interactive Documentation

### Swagger UI Access
URL: {BASE_URL}/docs

The service provides interactive API documentation via Swagger UI where you can:
- View all available endpoints
- Test API calls directly in the browser
- See request/response schemas
- Download OpenAPI specification

### Testing Recommendations
1. Start with health check: /api/v1/health
2. Get available categories: /api/v1/news/categories
3. Retrieve basic article list: /api/v1/news?limit=5
4. Test trending functionality: /api/v1/news/trending

Document Version: 1.0
Last Updated: September 25, 2025
https://github.com/kr354f/trending-news-feed-microservice
