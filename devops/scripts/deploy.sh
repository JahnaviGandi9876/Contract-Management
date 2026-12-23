#!/usr/bin/env bash
set -euo pipefail

# deploy.sh - Deployment script for Contract Management System
# This script is called by Azure Pipelines deploy stage
# Environment variables from pipeline:
#   - NVD_API_KEY: OWASP Dependency Check NVD API key
#   - AGENT_PAT: Azure DevOps Personal Access Token (for self-hosted agent registration if needed)
#   - IMAGE_TAG: Docker image tag (defaults to pipeline build ID)

echo "🚀 Starting deployment of Contract Management System"

# Load environment variables with defaults
IMAGE_TAG="${IMAGE_TAG:-local}"
DEPLOY_ENV="${DEPLOY_ENV:-staging}"

echo "📋 Deployment Configuration:"
echo "   ENVIRONMENT: $DEPLOY_ENV"
echo "   IMAGE TAG: $IMAGE_TAG"
echo "   WORKDIR: $(pwd)"

# Validate required environment variables
if [[ -z "${NVD_API_KEY:-}" ]]; then
  echo "⚠️  WARNING: NVD_API_KEY not set (required for dependency checking)"
fi

if [[ -z "${AGENT_PAT:-}" ]]; then
  echo "⚠️  WARNING: AGENT_PAT not set (required for self-hosted agent scenarios)"
fi

# Create log directory
mkdir -p "$(pwd)/deployment-logs"
LOG_FILE="$(pwd)/deployment-logs/deploy-$(date +%Y%m%d-%H%M%S).log"

echo "📝 Logging to: $LOG_FILE"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "🔧 Checking Docker and Docker Compose availability..."
if ! command -v docker &> /dev/null; then
  echo "❌ ERROR: Docker is not installed or not in PATH"
  exit 1
fi

if ! command -v docker-compose &> /dev/null; then
  echo "❌ ERROR: Docker Compose is not installed or not in PATH"
  exit 1
fi

echo "✅ Docker and Docker Compose are available"

# Navigate to devops directory
cd "$(dirname "$0")/.." || exit 1
echo "📁 Working directory: $(pwd)"

echo "🧹 Cleaning up any existing containers..."
docker-compose down --remove-orphans || true

echo "🏗️  Building Docker images..."
docker-compose build --build-arg NVD_API_KEY="${NVD_API_KEY:-}" --pull

echo "🚀 Starting services..."
docker-compose up -d

echo "⏳ Waiting for services to be healthy..."
sleep 10

# Health check
echo "🏥 Performing health checks..."
MAX_RETRIES=30
RETRY_INTERVAL=5

for i in $(seq 1 $MAX_RETRIES); do
  echo "Health check attempt $i/$MAX_RETRIES..."
  
  # Check backend health
  if curl -f -s http://localhost:8000/health > /dev/null; then
    echo "✅ Backend health check passed"
    BACKEND_HEALTHY=true
  else
    echo "⚠️  Backend health check failed"
    BACKEND_HEALTHY=false
  fi
  
  # Check frontend (via nginx) health
  if curl -f -s http://localhost:3000 > /dev/null; then
    echo "✅ Frontend health check passed"
    FRONTEND_HEALTHY=true
  else
    echo "⚠️  Frontend health check failed"
    FRONTEND_HEALTHY=false
  fi
  
  if [[ "$BACKEND_HEALTHY" == true && "$FRONTEND_HEALTHY" == true ]]; then
    echo "🎉 All services are healthy!"
    break
  fi
  
  if [[ $i -eq $MAX_RETRIES ]]; then
    echo "❌ ERROR: Services did not become healthy within time limit"
    echo "🔍 Checking container logs..."
    docker-compose logs backend
    docker-compose logs frontend
    exit 1
  fi
  
  sleep $RETRY_INTERVAL
done

echo "📊 Deployment Summary:"
echo "   Backend:      http://localhost:8000"
echo "   Frontend:     http://localhost:3000"
echo "   API Docs:     http://localhost:8000/docs"
echo "   Health Check: http://localhost:8000/health"

# Test API functionality
echo "🧪 Testing API functionality..."
if curl -f -s http://localhost:8000/api/contracts > /dev/null; then
  echo "✅ API endpoint functional"
else
  echo "⚠️  API endpoint test failed"
fi

echo "📋 Deployment completed successfully at $(date)"
echo "🔗 Application URLs:"
echo "   - Backend API: http://localhost:8000"
echo "   - Frontend UI: http://localhost:3000"
echo "   - API Documentation: http://localhost:8000/docs"
echo "   - Health Check: http://localhost:8000/health"

# Output deployment information
cat > "$(pwd)/deployment-info.md" << EOF
# Deployment Information

**Timestamp:** $(date)
**Environment:** $DEPLOY_ENV
**Image Tag:** $IMAGE_TAG

## Services
- **Backend API:** FastAPI application running on port 8000
- **Frontend UI:** React/Vite application served by nginx on port 3000

## Health Checks
- Backend Health: http://localhost:8000/health
- Frontend Health: http://localhost:3000

## API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Management Commands
\`\`\`bash
# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs backend
docker-compose logs frontend

# Stop services
docker-compose down

# Restart services
docker-compose restart

# View running containers
docker-compose ps
\`\`\`

## Troubleshooting
If services are not healthy:
1. Check logs: \`docker-compose logs\`
2. Check container status: \`docker-compose ps\`
3. Verify ports are available: \`netstat -tuln | grep -E '8000|3000'\`

EOF

echo "📄 Deployment information saved to deployment-info.md"

exit 0