#!/usr/bin/env bash
set -euo pipefail

# deploy.sh - Local Docker Compose deployment script with health validation
# This script is designed to run on the agent VM from any working directory
# by resolving the repo root from the script location.

echo "🚀 Starting local Docker Compose deployment of Contract Management System"

# ------------------------------------------------------------------------------
# Configuration and defaults
# ------------------------------------------------------------------------------

# Resolve repository root from script location
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT" || {
    echo "❌ ERROR: Failed to change to repository root"
    exit 1
}

echo "📁 Repository root: $REPO_ROOT"

# Set image tag (short git SHA falling back to 'local')
if command -v git &> /dev/null && git rev-parse --is-inside-work-tree &> /dev/null; then
    IMAGE_TAG="$(git rev-parse --short HEAD)"
    echo "📦 Using git commit SHA as IMAGE_TAG: $IMAGE_TAG"
else
    IMAGE_TAG="local"
    echo "📦 Using default IMAGE_TAG: $IMAGE_TAG (git not available or not in repo)"
fi
export IMAGE_TAG

# Load optional environment overrides
export APP_NAME="${APP_NAME:-Contract Management System}"
export APP_VERSION="${APP_VERSION:-1.0.0}"
export CORS_ORIGINS="${CORS_ORIGINS:-http://localhost:5173,http://localhost:5174}"
export VITE_API_BASE_URL="${VITE_API_BASE_URL:-http://backend:8000}"
export LOG_LEVEL="${LOG_LEVEL:-INFO}"

echo "📋 Deployment Configuration:"
echo "   IMAGE_TAG:        $IMAGE_TAG"
echo "   APP_NAME:         $APP_NAME"
echo "   APP_VERSION:      $APP_VERSION"
echo "   CORS_ORIGINS:     (hidden for security)"
echo "   VITE_API_BASE_URL: $VITE_API_BASE_URL"
echo "   LOG_LEVEL:        $LOG_LEVEL"

# Health check configuration
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-120}"     # seconds
HEALTH_INTERVAL="${HEALTH_INTERVAL:-5}"     # seconds
HEALTH_MAX_RETRIES=$((HEALTH_TIMEOUT / HEALTH_INTERVAL))

echo "⚡ Health check configuration:"
echo "   Timeout:          ${HEALTH_TIMEOUT}s"
echo "   Interval:         ${HEALTH_INTERVAL}s"
echo "   Max retries:      $HEALTH_MAX_RETRIES"

# ------------------------------------------------------------------------------
# Pre-flight checks
# ------------------------------------------------------------------------------

echo "🔧 Checking prerequisites..."

# Check Docker availability
if ! command -v docker &> /dev/null; then
    echo "❌ ERROR: Docker is not installed or not in PATH"
    exit 1
fi

# Check Docker Compose availability
if ! docker compose version &> /dev/null; then
    # Fallback to docker-compose v1
    if ! command -v docker-compose &> /dev/null; then
        echo "❌ ERROR: Docker Compose is not installed or not in PATH"
        exit 1
    fi
    DOCKER_COMPOSE_CMD="docker-compose"
else
    DOCKER_COMPOSE_CMD="docker compose"
fi

echo "✅ Docker and Docker Compose are available"
echo "   Using command: $DOCKER_COMPOSE_CMD"

# ------------------------------------------------------------------------------
# Cleanup existing containers
# ------------------------------------------------------------------------------

echo "🧹 Cleaning up any existing containers..."
$DOCKER_COMPOSE_CMD -f devops/docker-compose.yml down --remove-orphans --volumes || true

# ------------------------------------------------------------------------------
# Build Docker images locally (no push/login)
# ------------------------------------------------------------------------------

echo "🏗️  Building Docker images locally..."
$DOCKER_COMPOSE_CMD -f devops/docker-compose.yml build \
    --build-arg APP_NAME="$APP_NAME" \
    --build-arg APP_VERSION="$APP_VERSION"

echo "✅ Docker images built successfully"

# ------------------------------------------------------------------------------
# Start services
# ------------------------------------------------------------------------------

echo "🚀 Starting services..."
$DOCKER_COMPOSE_CMD -f devops/docker-compose.yml up -d --remove-orphans

echo "⏳ Waiting for services to start..."
sleep 5

# ------------------------------------------------------------------------------
# Health check polling
# ------------------------------------------------------------------------------

echo "🏥 Starting health check polling..."

BACKEND_HEALTHY=false
FRONTEND_HEALTHY=false

for ((i=1; i<=HEALTH_MAX_RETRIES; i++)); do
    echo "⏱️  Health check attempt $i/$HEALTH_MAX_RETRIES..."
    
    # Check backend health (port 8000)
    if curl -f -s -o /dev/null --max-time 5 http://localhost:8000/health; then
        if [ "$BACKEND_HEALTHY" = false ]; then
            echo "✅ Backend health check passed"
            BACKEND_HEALTHY=true
        fi
    else
        echo "⚠️  Backend health check failed (attempt $i)"
    fi
    
    # Check frontend health (port 5173)
    if curl -f -s -o /dev/null --max-time 5 -H "Accept: text/html" http://localhost:5173/; then
        if [ "$FRONTEND_HEALTHY" = false ]; then
            echo "✅ Frontend health check passed"
            FRONTEND_HEALTHY=true
        fi
    else
        echo "⚠️  Frontend health check failed (attempt $i)"
    fi
    
    # Exit early if both services are healthy
    if [ "$BACKEND_HEALTHY" = true ] && [ "$FRONTEND_HEALTHY" = true ]; then
        echo "🎉 All services are healthy!"
        break
    fi
    
    # Exit if we've reached the maximum retries
    if [ $i -eq $HEALTH_MAX_RETRIES ]; then
        echo "❌ ERROR: Services did not become healthy within ${HEALTH_TIMEOUT}s timeout"
        
        # Debug information
        echo "🔍 Debug information:"
        $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml ps
        echo ""
        echo "📄 Backend logs (tail 100):"
        $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml logs --tail=100 backend || true
        echo ""
        echo "📄 Frontend logs (tail 100):"
        $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml logs --tail=100 frontend || true
        
        # Cleanup on failure
        echo "🧹 Cleaning up containers due to health check failure..."
        $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml down --remove-orphans
        
        exit 1
    fi
    
    # Wait before next attempt
    sleep "$HEALTH_INTERVAL"
done

# ------------------------------------------------------------------------------
# Deployment successful
# ------------------------------------------------------------------------------

echo "📊 Deployment Summary:"
echo "   Backend API:      http://localhost:8000"
echo "   Backend Health:   http://localhost:8000/health"
echo "   Frontend UI:      http://localhost:5173"
echo "   API Documentation: http://localhost:8000/docs"
echo "   ReDoc:           http://localhost:8000/redoc"

# Test API functionality
echo "🧪 Testing API functionality..."
if curl -f -s -o /dev/null --max-time 5 "http://localhost:8000/api/health"; then
    echo "✅ API health endpoint functional"
else
    echo "⚠️  API health endpoint test failed"
fi

if curl -f -s -o /dev/null --max-time 5 "http://localhost:8000/api/contracts"; then
    echo "✅ API contracts endpoint functional"
else
    echo "⚠️  API contracts endpoint test failed"
fi

# Optional: prune dangling images (taking care not to remove used images)
if [ "${PRUNE_DANGLING_IMAGES:-false}" = "true" ]; then
    echo "🧹 Pruning dangling Docker images..."
    docker image prune -f || true
    echo "✅ Dangling images pruned"
fi

echo "📋 Deployment completed successfully at $(date)"
echo ""
echo "🔗 Application URLs:"
echo "   - Backend API:      http://localhost:8000"
echo "   - Frontend UI:      http://localhost:5173"
echo "   - Health Check:     http://localhost:8000/health"
echo "   - API Docs:         http://localhost:8000/docs"
echo "   - ReDoc:           http://localhost:8000/redoc"
echo ""
echo "📝 Management commands:"
echo "   View logs:          $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml logs -f"
echo "   View backend logs:  $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml logs backend"
echo "   View frontend logs: $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml logs frontend"
echo "   Stop services:      $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml down"
echo "   Restart services:    $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml restart"
echo "   View containers:     $DOCKER_COMPOSE_CMD -f devops/docker-compose.yml ps"

exit 0