#!/bin/bash

# Trending Tweets Microservice - Deployment Script
# This script automates the deployment process for different environments

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="trending-tweets"
REGISTRY="yourregistry"  # Replace with your container registry
VERSION="${VERSION:-latest}"
ENVIRONMENT="${ENVIRONMENT:-development}"

# Functions
log() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
    exit 1
}

usage() {
    echo "Usage: $0 [OPTIONS] COMMAND"
    echo ""
    echo "Commands:"
    echo "  build       Build Docker image"
    echo "  push        Push Docker image to registry"
    echo "  deploy      Deploy to Kubernetes"
    echo "  docker      Deploy using Docker Compose"
    echo "  test        Run tests"
    echo "  clean       Clean up resources"
    echo ""
    echo "Options:"
    echo "  -e, --env ENVIRONMENT    Set environment (development, staging, production)"
    echo "  -v, --version VERSION    Set image version tag"
    echo "  -r, --registry REGISTRY  Set container registry"
    echo "  -h, --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 build"
    echo "  $0 -e production -v v1.0.0 deploy"
    echo "  $0 docker"
}

check_requirements() {
    log "Checking requirements..."
    
    # Check if Docker is installed
    if ! command -v docker &> /dev/null; then
        error "Docker is not installed. Please install Docker first."
    fi
    
    # Check if kubectl is installed (for Kubernetes deployment)
    if [[ "$1" == "deploy" ]] && ! command -v kubectl &> /dev/null; then
        error "kubectl is not installed. Please install kubectl for Kubernetes deployment."
    fi
    
    # Check if docker-compose is installed (for Docker deployment)
    if [[ "$1" == "docker" ]] && ! command -v docker-compose &> /dev/null; then
        error "docker-compose is not installed. Please install docker-compose."
    fi
    
    log "Requirements check passed"
}

build_image() {
    log "Building Docker image..."
    
    docker build \
        --tag "${REGISTRY}/${APP_NAME}:${VERSION}" \
        --tag "${REGISTRY}/${APP_NAME}:latest" \
        --build-arg ENVIRONMENT="${ENVIRONMENT}" \
        .
    
    log "Docker image built successfully: ${REGISTRY}/${APP_NAME}:${VERSION}"
}

push_image() {
    log "Pushing Docker image to registry..."
    
    docker push "${REGISTRY}/${APP_NAME}:${VERSION}"
    docker push "${REGISTRY}/${APP_NAME}:latest"
    
    log "Docker image pushed successfully"
}

deploy_kubernetes() {
    log "Deploying to Kubernetes..."
    
    # Check if kubectl is configured
    if ! kubectl cluster-info &> /dev/null; then
        error "kubectl is not configured or cluster is not accessible"
    fi
    
    # Create namespace if it doesn't exist
    kubectl create namespace trending-tweets --dry-run=client -o yaml | kubectl apply -f -
    
    # Apply Kubernetes manifests
    kubectl apply -f deployment/kubernetes.yaml -n trending-tweets
    
    # Wait for deployment to be ready
    log "Waiting for deployment to be ready..."
    kubectl rollout status deployment/trending-tweets -n trending-tweets --timeout=300s
    kubectl rollout status deployment/redis -n trending-tweets --timeout=300s
    
    # Display service information
    log "Deployment completed successfully!"
    kubectl get pods -n trending-tweets
    kubectl get services -n trending-tweets
}

deploy_docker() {
    log "Deploying using Docker Compose..."
    
    # Check if .env file exists
    if [[ ! -f .env ]]; then
        warn ".env file not found. Creating from .env.example..."
        if [[ -f .env.example ]]; then
            cp .env.example .env
            warn "Please edit .env file with your configuration before running again."
            exit 1
        else
            error ".env.example file not found. Please create .env file manually."
        fi
    fi
    
    # Deploy based on environment
    if [[ "$ENVIRONMENT" == "development" ]]; then
        docker-compose --profile development up -d
    elif [[ "$ENVIRONMENT" == "production" ]]; then
        docker-compose up -d
    else
        docker-compose up -d
    fi
    
    log "Docker Compose deployment completed!"
    docker-compose ps
}

run_tests() {
    log "Running tests..."
    
    # Build test image
    docker build -t "${APP_NAME}-test" -f Dockerfile.test . || {
        warn "Dockerfile.test not found, running tests in main container"
        docker run --rm -v "$(pwd):/app" -w /app python:3.11-slim bash -c "
            pip install -r requirements.txt &&
            python -m pytest tests/ -v --cov=app --cov-report=html
        "
    }
    
    log "Tests completed successfully"
}

clean_resources() {
    log "Cleaning up resources..."
    
    # Clean Docker resources
    docker-compose down -v --remove-orphans 2>/dev/null || true
    docker system prune -f
    
    # Clean Kubernetes resources (optional)
    read -p "Do you want to clean Kubernetes resources? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        kubectl delete namespace trending-tweets --ignore-not-found=true
    fi
    
    log "Cleanup completed"
}

create_secrets() {
    log "Creating Kubernetes secrets..."
    
    # Check if secrets already exist
    if kubectl get secret twitter-secrets -n trending-tweets &> /dev/null; then
        warn "Twitter secrets already exist. Skipping creation."
    else
        # Create Twitter API secrets
        read -p "Enter Twitter API Key: " -s TWITTER_API_KEY
        echo
        read -p "Enter Twitter API Secret: " -s TWITTER_API_SECRET
        echo
        read -p "Enter Twitter Access Token: " -s TWITTER_ACCESS_TOKEN
        echo
        read -p "Enter Twitter Access Token Secret: " -s TWITTER_ACCESS_TOKEN_SECRET
        echo
        read -p "Enter Twitter Bearer Token: " -s TWITTER_BEARER_TOKEN
        echo
        
        kubectl create secret generic twitter-secrets \
            --from-literal=api_key="$TWITTER_API_KEY" \
            --from-literal=api_secret="$TWITTER_API_SECRET" \
            --from-literal=access_token="$TWITTER_ACCESS_TOKEN" \
            --from-literal=access_token_secret="$TWITTER_ACCESS_TOKEN_SECRET" \
            --from-literal=bearer_token="$TWITTER_BEARER_TOKEN" \
            -n trending-tweets
    fi
    
    # Create API secrets (optional)
    read -p "Do you want to set an API key for authentication? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Enter API Key: " -s API_KEY
        echo
        kubectl create secret generic api-secrets \
            --from-literal=api_key="$API_KEY" \
            -n trending-tweets
    fi
    
    log "Secrets created successfully"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -e|--env)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -v|--version)
            VERSION="$2"
            shift 2
            ;;
        -r|--registry)
            REGISTRY="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        build|push|deploy|docker|test|clean|secrets)
            COMMAND="$1"
            shift
            ;;
        *)
            error "Unknown option: $1"
            ;;
    esac
done

# Check if command is provided
if [[ -z "${COMMAND:-}" ]]; then
    error "No command provided. Use -h for help."
fi

# Main execution
log "Starting deployment process..."
log "Environment: $ENVIRONMENT"
log "Version: $VERSION"
log "Registry: $REGISTRY"

case $COMMAND in
    build)
        check_requirements
        build_image
        ;;
    push)
        check_requirements
        push_image
        ;;
    deploy)
        check_requirements deploy
        create_secrets
        deploy_kubernetes
        ;;
    docker)
        check_requirements docker
        deploy_docker
        ;;
    test)
        check_requirements
        run_tests
        ;;
    clean)
        clean_resources
        ;;
    secrets)
        check_requirements deploy
        create_secrets
        ;;
    *)
        error "Unknown command: $COMMAND"
        ;;
esac

log "Operation completed successfully!"
