# Containerization Impact Mapping Report

## Executive Summary
This document maps the impact of introducing Docker containerization (`devops/Dockerfile.backend`, `devops/Dockerfile.frontend`, and `devops/docker-compose.yml`) on the existing Contract Management System codebase. The analysis identifies required changes, configuration dependencies, and operational implications for moving from local development to containerized deployment.

## Backend Analysis

### 1. Runtime Requirements Analysis

**Package Dependencies (`backend/requirements.txt`):**
- **Core Dependencies Present:** `fastapi`, `uvicorn[standard]`, `pydantic`, `pytest`, `httpx`
- **Missing Dependencies Identified:** 
  - **Logging & Monitoring:** Standard Python logging is used but no specific monitoring packages
  - **Queue/Database:** No external queue broker (RabbitMQ, Redis) or database (PostgreSQL, MongoDB) dependencies
  - **Service Dependencies:** `queue_config.py` defines mock workers but doesn't require external message brokers

**External Service Dependencies:**
- **No External Databases Required:** Persistence is in-memory (mock data store in `backend/app/routes/contracts.py`)
- **No Message Queue Required:** Worker configuration in `backend/app/core/queue_config.py` is self-contained with mock implementations
- **No External Authentication:** No OAuth/SSO dependencies identified
- **No File Storage:** No cloud storage (S3, Azure Blob) dependencies

### 2. Runtime Configuration (`backend/app/config.py`)

**Environment Variables Required:**
- `APP_NAME`: Optional, defaults to "Contract Management API"
- `APP_VERSION`: Optional, defaults to "0.1.0"
- `CORS_ORIGINS`: **CRITICAL FOR CONTAINERIZATION** - Must include containerized frontend origin(s)

**CORS Configuration Impact:**
Current default: `"http://localhost:5173,http://127.0.0.1:5173"`
For containerization, must add:
- Frontend container service name (e.g., `http://frontend:80`)
- Possibly host port mappings (e.g., `http://localhost:3000`)

### 3. Application Entry Point (`backend/app/main.py`)

**Uvicorn Start Command:** `uvicorn app.main:app`
**Working Directory:** Must be `/backend` (relative to repository root)
**Module Path:** `app.main:app` (FastAPI application instance)

**Health Endpoints:**
- `GET /health`: Returns `{"status": "healthy", "timestamp": "..."}`
- `GET /api/health`: Returns `{"status": "healthy", "version": "0.1.0"}`

**Middleware Configuration:**
- CORS middleware configured with origins from `settings.cors_origins`
- No rate limiting or additional middleware detected

### 4. Service Layer Analysis (`backend/app/services/`)

**All services are self-contained:**
- `AnalyticsService`, `RuleService`, `SearchService`, `StandardizationService`, `ValidationService`
- No external service calls requiring network access
- All operations work with in-memory/mock data

### 5. Persistence Pattern Analysis

**Current Implementation:**
- In-memory data store initialized in `backend/app/routes/contracts.py` via `_initial_contracts()`
- No database persistence layer
- No file-based storage
- Mock worker registry in `backend/app/core/queue_config.py`

**Containerization Implications:**
- **Stateless Service:** Backend can be scaled horizontally
- **Data Loss on Restart:** All contract data and processing jobs will be lost on container restart
- **No Data Migration Required:** No database schema to migrate
- **Development/Testing Only:** Production would require persistent storage

## Frontend Analysis

### 1. Build Configuration (`frontend/vite.config.js`)

**Development Proxy Configuration:**
```javascript
proxy: {
  "/api": {
    target: process.env.VITE_API_PROXY_TARGET || "http://localhost:8000",
    changeOrigin: true,
  },
}
```

**Containerization Impact:**
- Proxy only works in development mode (`npm run dev`)
- Production build (`npm run build`) needs nginx reverse proxy
- **Recommended Container Setup:** Nginx serving static files with `/api` proxy to backend service

### 2. API Client Configuration (`src/api/client.js`)

**Base URL Configuration:**
```javascript
// Current implementation uses relative paths
const contractApi = axios.create({
  baseURL: '/api',
  // ...
});
```

**Environment Variable Analysis:**
- No `VITE_API_URL` or similar environment variable detected
- Uses relative `/api` path which works with nginx proxy
- **Build-time vs Runtime:** API URL is runtime-resolved, not baked into build

### 3. Build Output (`npm run build`)

**Expected Output Structure:**
- All static assets in `/frontend/dist/` directory
- HTML entry point: `index.html`
- No server-side rendering (SPA)
- **Container Serving:** Nginx serves `dist/` directory

## Containerization Impact Matrix

### 1. Port Mapping Requirements

| Service | Container Port | Recommended Host Port | Protocol | Notes |
|---------|---------------|----------------------|----------|-------|
| Backend | 8000 | 8000 | HTTP | FastAPI default port |
| Frontend | 80 | 3000 | HTTP | Nginx serving static files |
| **Conflicts Resolved:** | 5173 (dev) → 80 (prod) | 3000 vs 5173 | | No port 5173 in production |

**Rationale:**
- Frontend development port 5173 conflicts with production standard (80)
- Map host port 3000 to container port 80 for clean separation
- Backend keeps standard port 8000 for consistency

### 2. Service Naming Convention

| Service Name | Container Name | Network Alias | Description |
|-------------|---------------|--------------|-------------|
| Backend | `backend` | `backend` | FastAPI service |
| Frontend | `frontend` | `frontend` | Nginx serving React app |

**Network Communication:**
- Frontend container → Backend: `http://backend:8000`
- Backend CORS → Frontend: `http://frontend:80`

### 3. Environment Variables Required

**Backend Container:**
```bash
APP_NAME=Contract Management API
APP_VERSION=0.1.0
CORS_ORIGINS=http://localhost:3000,http://frontend:80,http://localhost:5173,http://127.0.0.1:5173
```

**Frontend Container:**
```bash
# Build-time variables (VITE_*)
VITE_API_PROXY_TARGET=http://backend:8000  # For development proxy
```

### 4. Build Context Requirements

**Repository Structure:**
```
/workspace/
├── backend/          # Backend source
├── frontend/         # Frontend source
├── devops/           # Dockerfiles & Compose
└── .dockerignore    # Global ignore patterns
```

**Docker Build Context:** Root directory (`/workspace`)
**Dockerfile Locations:** `devops/Dockerfile.backend`, `devops/Dockerfile.frontend`

**Copy Paths Required:**
- Backend: `COPY backend/requirements.txt .`, `COPY backend/ ./backend/`
- Frontend: `COPY frontend/package.json .`, `COPY frontend/ ./frontend/`

### 5. `.dockerignore` Requirements

**Minimum Recommended Patterns:**
```dockerignore
# Git
.git/
.gitignore

# Development artifacts
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
env/
venv/
ENV/

# Node.js
node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*

# IDE
.vscode/
.idea/
*.swp
*.swo

# Build outputs
dist/
build/

# Logs
logs/
*.log

# Secrets
.env
.env.local
```

**Build Context Optimization:** Exclude unnecessary files to reduce image size and build time.

## Critical Impact Areas

### 1. Data Persistence

**Current State:** In-memory only
**Container Impact:** Data lost on container restart
**Recommendation:** For production readiness, implement:
- Persistent volume for mock data
- Or transition to proper database (PostgreSQL)

### 2. Service Discovery

**Current State:** Hardcoded localhost references
**Container Impact:** Must use Docker service names
**Changes Required:**
- Frontend: Proxy target from `localhost:8000` to `backend:8000`
- Backend: CORS origins to include `frontend:80`

### 3. Development vs Production

**Development:** Vite dev server with proxy
**Production:** Nginx serving static files with reverse proxy
**Build Process:** Must handle both environments

### 4. Health Monitoring

**Current State:** Basic health endpoints (`/health`, `/api/health`)
**Container Impact:** Suitable for k8s liveness/readiness probes
**Recommendation:** Add metrics endpoint for monitoring

## Recommendations

### 1. Immediate Actions (Sprint 2)

1. **Create Dockerfiles:** Multi-stage builds for both services
2. **Create docker-compose.yml:** With network configuration
3. **Update CORS Configuration:** Add container service origins
4. **Create `.dockerignore`:** Optimize build context
5. **Document Port Mapping:** Standardize on 3000:80 for frontend

### 2. Future Considerations (Sprint 3+)

1. **Persistent Storage:** Add database service (PostgreSQL)
2. **Production Builds:** Optimize frontend production build
3. **Health Checks:** Enhanced monitoring endpoints
4. **CI/CD Pipeline:** Automated builds and tests
5. **Environment Configurations:** Separate dev/staging/prod

### 3. Risk Areas

| Risk | Impact | Mitigation |
|------|--------|------------|
| Data loss on restart | High | Add persistent volume or database |
| CORS misconfiguration | Medium | Test cross-origin requests |
| Port conflicts | Low | Standardize on 3000:80 mapping |
| Build context bloat | Low | Comprehensive `.dockerignore` |
| Service discovery failure | Medium | Use Docker DNS/service names |

## Conclusion

The containerization of the Contract Management System is feasible with minimal code changes. The main impacts are:

1. **Network Configuration:** Must update CORS origins and service communication to use Docker service names
2. **Port Standardization:** Settle on 3000:80 for frontend, 8000:8000 for backend
3. **Build Context:** Dockerfiles in `devops/` with root context requires careful COPY paths
4. **Persistence Awareness:** Acknowledge data loss implications of in-memory storage

The system's modular architecture and lack of external dependencies make it well-suited for containerization. The mock implementations in queue configuration and data storage simplify the initial container deployment but highlight the need for persistent storage in production scenarios.

**Next Steps:** Implement the Dockerfiles and docker-compose.yml with the configurations outlined in this report, focusing first on making the services communicate correctly within the container network.