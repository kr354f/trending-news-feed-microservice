# Trending Tweets Microservice

A production-ready microservice for analyzing trending tweets with a focus on telecommunications industry keywords. Built with FastAPI, Redis caching, and comprehensive monitoring capabilities.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://docker.com)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Ready-blue.svg)](https://kubernetes.io)

## 🚀 Features

### Core Functionality
- **Tweet Search**: Search tweets by hashtags or keywords with language filtering
- **Trend Analysis**: Real-time analysis of tweet engagement and trending topics
- **Telecom Focus**: Enhanced analysis for telecommunications industry keywords
- **Caching**: Redis-based caching for improved performance and reduced API calls
- **Rate Limiting**: Twitter API compliant rate limiting with automatic backoff

### Production Features
- **Async/Await**: Full async implementation for optimal performance
- **Structured Logging**: JSON-based logging with correlation IDs
- **Health Checks**: Comprehensive health monitoring endpoints
- **Metrics**: Performance metrics and observability
- **Security**: Optional API key authentication and input validation
- **Error Handling**: Comprehensive error handling with structured responses

### Telecom Industry Features
- **Keyword Detection**: Automatic detection of 50+ telecom-specific keywords
- **Relevance Scoring**: Advanced scoring system for telecom content (0.0-1.0 scale)
- **Industry Boost**: Configurable boost multipliers for telecom-related content
- **Category Analysis**: Keywords organized by primary, secondary, technology, and standards

## 📋 Table of Contents

- [Quick Start](#quick-start)
- [API Documentation](#api-documentation)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [Development](#development)
- [Architecture](#architecture)
- [Testing](#testing)
- [Monitoring](#monitoring)
- [Contributing](#contributing)

## 🏃‍♂️ Quick Start

### Prerequisites
- Python 3.11+
- Redis server
- Twitter API v2 credentials (Bearer Token required)
- Docker (optional)

### Local Development Setup

1. **Clone the repository**
```bash
git clone <repository-url>
cd Tweets\ Microservice
```

2. **Create and activate virtual environment**
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment**
```bash
# Copy environment template
cp .env.example .env

# Edit .env with your Twitter API credentials
# At minimum, set:
# TWITTER_BEARER_TOKEN=your_bearer_token_here
```

5. **Start Redis server**
```bash
# Using Docker
docker run -d -p 6379:6379 redis:7-alpine

# Or install locally (varies by OS)
```

6. **Run the application**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

7. **Access the API**
- API Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/v1/health
- Metrics: http://localhost:8000/api/v1/metrics

### Docker Quick Start

```bash
# Using Docker Compose (recommended)
docker-compose up -d

# Or build and run manually
docker build -t trending-tweets .
docker run -p 8000:8000 --env-file .env trending-tweets
```

## 📖 API Documentation

### Base URL
```
http://localhost:8000/api/v1
```

### Authentication
Optional API key authentication via Bearer token:
```bash
Authorization: Bearer your_api_key_here
```

### Core Endpoints

#### 1. Search Tweets by Hashtags
```http
POST /tweets/search/hashtags
Content-Type: application/json

{
  "hashtags": ["#5G", "#Nokia"],
  "language": "en",
  "max_results": 10
}
```

**Response:**
```json
{
  "tweets": [
    {
      "id": "1234567890",
      "text": "Nokia leads global 5G expansion with eMBB technology! #5G #Nokia",
      "author": "technews",
      "created_at": "2023-12-01T10:00:00Z",
      "engagement_score": 0.91,
      "retweet_count": 50,
      "like_count": 120,
      "reply_count": 25,
      "is_telecom_related": true,
      "telecom_keywords": ["5g", "nokia", "embb"]
    }
  ],
  "cached": false,
  "total_count": 1,
  "search_metadata": {
    "hashtags": ["#5G", "#Nokia"],
    "language": "en",
    "cache_hit": false,
    "telecom_related_count": 1
  }
}
```

#### 2. Search Tweets by Topic/Keywords
```http
POST /tweets/search/topic
Content-Type: application/json

{
  "keywords": ["5G technology", "network slicing"],
  "language": "en",
  "max_results": 15
}
```

#### 3. Get Trending Topics
```http
GET /trending?max_topics=10
```

**Response:**
```json
{
  "trending": [
    {
      "topic": "#5G",
      "score": 0.94,
      "tweet_count": 150,
      "related_keywords": ["nokia", "embb", "network"],
      "is_telecom_related": true,
      "telecom_boost_applied": true,
      "last_updated": "2023-12-01T10:00:00Z"
    }
  ],
  "generated_at": "2023-12-01T10:00:00Z",
  "cache_status": "hit",
  "total_topics": 1
}
```

#### 4. Get Telecom-Specific Trending Topics
```http
GET /trending/telecom?max_topics=10
```

#### 5. Health Check
```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2023-12-01T10:00:00Z",
  "version": "1.0.0",
  "dependencies": {
    "twitter_api": "healthy",
    "redis_cache": "healthy"
  },
  "uptime_seconds": 3600.5
}
```

#### 6. Service Metrics
```http
GET /metrics
```

## ⚙️ Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TWITTER_BEARER_TOKEN` | Yes | - | Twitter API v2 Bearer Token |
| `REDIS_URL` | No | `redis://localhost:6379/0` | Redis connection URL |
| `API_KEY` | No | - | Optional API key for authentication |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `ENVIRONMENT` | No | `production` | Environment (development, staging, production) |
| `CACHE_EXPIRE_SECONDS` | No | `300` | Default cache expiration time |
| `TELECOM_BOOST_MULTIPLIER` | No | `1.5` | Boost multiplier for telecom content |

### Telecom Keywords Configuration

The service includes 50+ telecommunications keywords organized in categories:

**Primary Keywords:**
- 5G, Nokia, eMBB, URLLC, mMTC, RAN, Core Network, Network Slicing, Edge Computing

**Secondary Keywords:**
- Telecommunications, Wireless, Mobile Network, Carrier, Operator, Infrastructure

**Technology Keywords:**
- Beamforming, Massive MIMO, Small Cells, Carrier Aggregation, Millimeter Wave

**Standards Keywords:**
- 3GPP, ETSI, O-RAN, vRAN, Cloud RAN

## 🚀 Deployment

### Docker Deployment

#### Development Environment
```bash
# Start with development tools (Redis GUI)
docker-compose --profile development up -d
```

#### Production Environment
```bash
# Production deployment
docker-compose up -d
```

#### With Monitoring Stack
```bash
# Include Prometheus and Grafana
docker-compose --profile monitoring up -d
```

### Kubernetes Deployment

1. **Prepare secrets:**
```bash
# Run the deployment script to create secrets interactively
./deployment/deploy.sh secrets
```

2. **Deploy to Kubernetes:**
```bash
# Using deployment script
./deployment/deploy.sh -e production deploy

# Or manually
kubectl apply -f deployment/kubernetes.yaml
```

3. **Verify deployment:**
```bash
kubectl get pods -n trending-tweets
kubectl get services -n trending-tweets
```

### Cloud Platform Deployments

#### AWS EKS
```bash
# Configure kubectl for EKS
aws eks update-kubeconfig --region us-west-2 --name your-cluster

# Deploy
./deployment/deploy.sh -e production deploy
```

#### Google GKE
```bash
# Configure kubectl for GKE
gcloud container clusters get-credentials your-cluster --zone us-central1-a

# Deploy
./deployment/deploy.sh -e production deploy
```

#### Azure AKS
```bash
# Configure kubectl for AKS
az aks get-credentials --resource-group your-rg --name your-cluster

# Deploy
./deployment/deploy.sh -e production deploy
```

## 🔧 Development

### Project Structure
```
Tweets Microservice/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration management
│   ├── models.py            # Pydantic models
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py        # API endpoints
│   └── services/
│       ├── __init__.py
│       ├── twitter_service.py    # Twitter API integration
│       ├── cache_service.py      # Redis caching
│       └── trend_analyzer.py     # Trend analysis logic
├── tests/
│   ├── __init__.py
│   ├── conftest.py          # Test configuration
│   ├── api/
│   │   └── test_routes.py   # API endpoint tests
│   └── services/
│       ├── test_twitter_service.py
│       ├── test_cache_service.py
│       └── test_trend_analyzer.py
├── deployment/
│   ├── kubernetes.yaml      # Kubernetes manifests
│   └── deploy.sh           # Deployment script
├── docs/                   # Documentation
├── docker-compose.yml      # Docker Compose configuration
├── Dockerfile             # Container definition
├── requirements.txt       # Python dependencies
├── .env.example          # Environment template
└── README.md             # This file
```

### Local Development

1. **Install development dependencies:**
```bash
pip install -r requirements.txt
```

2. **Run tests:**
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/services/test_twitter_service.py -v
```

3. **Code formatting:**
```bash
# Format code
black app/ tests/

# Sort imports
isort app/ tests/

# Lint code
flake8 app/ tests/
```

4. **Run development server:**
```bash
uvicorn app.main:app --reload --log-level debug
```

### API Development Tips

- All endpoints support correlation IDs via `X-Correlation-ID` header
- Use structured logging with correlation IDs for tracing
- Implement proper error handling with structured error responses
- Add comprehensive tests for new features
- Follow async/await patterns throughout

## 🏗️ Architecture

### High-Level Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Client Apps   │───▶│  Load Balancer  │───▶│   API Gateway   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
                       ┌─────────────────────────────────┼─────────────────────────────────┐
                       │                                 ▼                                 │
                       │        ┌─────────────────────────────────────┐                   │
                       │        │     Trending Tweets Service        │                   │
                       │        │  ┌─────────┐  ┌─────────────────┐  │                   │
                       │        │  │   API   │  │   Background    │  │                   │
                       │        │  │ Routes  │  │     Tasks       │  │                   │
                       │        │  └─────────┘  └─────────────────┘  │                   │
                       │        └─────────────────────────────────────┘                   │
                       │                         │                                         │
                       │         ┌──────────────┼──────────────┐                         │
                       │         ▼              ▼              ▼                         │
                       │ ┌───────────────┐ ┌──────────┐ ┌─────────────┐                 │
                       │ │ Twitter API   │ │  Redis   │ │ Monitoring  │                 │
                       │ │   Service     │ │  Cache   │ │  & Metrics  │                 │
                       │ └───────────────┘ └──────────┘ └─────────────┘                 │
                       └─────────────────────────────────────────────────────────────────┘
```

### Service Components

1. **API Layer** (`app/api/routes.py`)
   - RESTful endpoints
   - Request validation
   - Response serialization
   - Error handling

2. **Business Logic** (`app/services/`)
   - **Twitter Service**: API integration with rate limiting
   - **Cache Service**: Redis caching with TTL management
   - **Trend Analyzer**: Telecom keyword detection and scoring

3. **Data Models** (`app/models.py`)
   - Pydantic models for validation
   - Request/response schemas
   - Configuration models

4. **Configuration** (`app/config.py`)
   - Environment-based configuration
   - Settings validation
   - Secrets management

### Caching Strategy

- **Search Results**: 3-minute TTL for tweet searches
- **Trending Topics**: 10-minute TTL for trending analysis
- **Health Checks**: 1-minute TTL for system status
- **Invalidation**: Pattern-based cache invalidation

### Rate Limiting

- **Twitter API**: 450 requests per 15-minute window
- **Service API**: Configurable per-client rate limiting
- **Backoff Strategy**: Exponential backoff for API errors

## 🧪 Testing

### Test Structure

```
tests/
├── conftest.py              # Test fixtures and configuration
├── api/
│   ├── test_routes.py       # API endpoint tests
│   └── test_integration.py  # Integration tests
└── services/
    ├── test_twitter_service.py     # Twitter service tests
    ├── test_cache_service.py       # Cache service tests
    └── test_trend_analyzer.py      # Trend analyzer tests
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html --cov-report=term

# Run specific test categories
pytest tests/api/ -v                    # API tests only
pytest tests/services/ -v               # Service tests only

# Run tests with specific markers
pytest -m "not integration" -v         # Skip integration tests
pytest -m "slow" -v                    # Run only slow tests
```

### Test Categories

- **Unit Tests**: Individual component testing with mocks
- **Integration Tests**: Service integration testing
- **API Tests**: Endpoint testing with test client
- **Performance Tests**: Load and stress testing

### Mocking Strategy

- **Twitter API**: Mock HTTP responses and rate limiting
- **Redis Cache**: Mock cache operations and failures
- **External Dependencies**: Mock all external service calls

## 📊 Monitoring

### Health Checks

The service provides comprehensive health checking:

```bash
# Basic health check
curl http://localhost:8000/api/v1/health

# Detailed metrics
curl http://localhost:8000/api/v1/metrics
```

### Metrics

Available metrics include:

- **Request Metrics**: Total requests, requests per minute, response times
- **Cache Metrics**: Hit rate, memory usage, connection count
- **Twitter API Metrics**: Rate limit status, API call counts
- **System Metrics**: CPU usage, memory usage, uptime

### Logging

Structured JSON logging with:

- **Correlation IDs**: Request tracing across services
- **Log Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL
- **Contextual Data**: User actions, performance data, error details

### Observability Stack

Optional monitoring stack with Docker Compose:

- **Prometheus**: Metrics collection and alerting
- **Grafana**: Dashboards and visualization
- **Redis Commander**: Redis data exploration

## 🤝 Contributing

### Development Workflow

1. **Fork the repository**
2. **Create a feature branch**
```bash
git checkout -b feature/your-feature-name
```

3. **Make your changes**
4. **Add tests for new functionality**
5. **Run the test suite**
```bash
pytest
```

6. **Format your code**
```bash
black app/ tests/
isort app/ tests/
```

7. **Commit your changes**
```bash
git commit -m "Add: your feature description"
```

8. **Push to your fork and create a Pull Request**

### Code Standards

- **Python Style**: Follow PEP 8, use Black for formatting
- **Type Hints**: Add type hints for all functions and methods
- **Docstrings**: Use Google-style docstrings
- **Testing**: Maintain >90% test coverage
- **Async/Await**: Use async patterns for I/O operations

### Pull Request Guidelines

- **Description**: Clearly describe the changes and why they're needed
- **Tests**: Include tests for new functionality
- **Documentation**: Update documentation for API changes
- **Breaking Changes**: Clearly mark any breaking changes

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- **FastAPI**: For the excellent async web framework
- **Twitter API v2**: For providing access to real-time tweet data
- **Redis**: For high-performance caching capabilities
- **Telecom Industry**: For inspiring the domain-specific features

## 📞 Support

- **Issues**: Report bugs and request features via GitHub Issues
- **Documentation**: Additional documentation available in `/docs`
- **Community**: Join our discussions for questions and support

---

**Built with ❤️ for the telecommunications industry**
