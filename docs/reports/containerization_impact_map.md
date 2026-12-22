# Containerization Change Impact Mapping (Backend and Frontend)

**Date:** Generated during Sprint 2 containerization analysis  
**Author:** DevOps Specialist (Docker & CI/CD)  
**Project:** Contract Management System  
**Repository Context:** Brownfield Python FastAPI + React/Vite application  

## Executive Summary

This document maps the impact of adding Docker containerization (`devops/Dockerfile.backend`, `devops/Dockerfile.frontend`, and `devops/docker-compose.yml`) to the existing Contract Management System codebase. The analysis resolves build context, runtime inconsistencies, API routing, dependency completeness, and persistence impacts, culminating in a file-level change table for Sprint 2 containerization work.

---

## 1. Build Context Analysis

### Current Repository Structure
```
/workspace/
├── backend/           # FastAPI application
│   ├── app/
│   ├── requirements.txt
│   └── ... 
├── frontend/         # React/Vite application
│   ├── src/
│   ├── package.json
│   ├── vite.config.js
│   └── ...
└── devops/           # Proposed Docker artifacts location
```

### Build Context Requirements
- **Dockerfile Location**: `devops/Dockerfile.backend` and `devops/Dockerfile.frontend`
- **Required Access**: Both Dockerfiles need to access:
  - `backend/requirements.txt` (for Python dependencies)
  - `frontend/package.json` (for Node dependencies)
  - `backend/app/` (source code)
  - `frontend/src/` (source code)

### Context Decision
**Resolution**: Use repository root (`/workspace/`) as build context for both Dockerfiles.

**Justification**:
1. All required source files are within reach from root
2. Consistent context allows shared `.dockerignore` patterns
3. Matches standard Docker Compose practice of `build.context: .`

### Docker Compose Configuration
```yaml
services:
  backend:
    build:
      context: .
      dockerfile: devops/Dockerfile.backend
  frontend:
    build:
      context: .
      dockerfile: devops/Dockerfile.frontend
```

### `.dockerignore` Requirement
**Yes**, a root `.dockerignore` is needed to:
- Exclude development artifacts (`.git`, `node_modules`, `__pycache__`)
- Exclude IDE configuration files (`.vscode/`, `.idea/`)
- Exclude test and build artifacts

---

## 2. Port and Runtime Inconsistencies

### Current Port Usage Analysis

| Component | Development Port | BRD References | Production Target |
|-----------|------------------|----------------|-------------------|
| **Frontend** | 5173 (Vite dev server) | 5173, 3000, 80 | 80 (nginx) |
| **Backend** | 8000 (uvicorn) | 8000 | 8000 |
| **API Proxy** | 5173 → 8000 (Vite) | - | 80 → 8000 (nginx) |

### Base Image Version Conflicts

**BRD Inconsistencies Found**:
1. **Python**: References both 3.11 and 3.12
2. **Node**: References both 18 and 20

**Actual Current Requirements**:
- **Python**: `backend/requirements.txt` specifies `fastapi>=0.115.0` (supports 3.11+, no version constraint)
- **Node**: `frontend/package.json` → `"type": "module"` (requires Node ≥14.8.0, Node 16+ recommended)

### Proposed Consistent Configuration

| Component | Base Image | Port (Container) | Port (Host) |
|-----------|------------|------------------|-------------|
| **Backend** | `python:3.12-alpine` | 8000 | 8000 |
| **Frontend** | `node:20-alpine` (build) + `nginx:alpine` (runtime) | 80 | 3000 |

**Justification**:
1. Python 3.12 is current stable with best Alpine support
2. Node 20 is current LTS with full ES module support
3. Standard web port 80 for nginx simplifies production routing
4. Maps to host port 3000 to avoid root privileges

### Validation Against Current Configuration
- **✓ VITE_PORT**: `vite.config.js` defines `port: 5173` (development only, nginx will serve on 80)
- **✓ package.json engines**: No explicit engine constraints, Node 20 compatible
- **✓ Backend port**: FastAPI runs on 8000 consistently

---

## 3. Frontend to Backend Routing in Containers

### Current Development Routing
- **Source**: `frontend/src/api/client.js`
- **Base URL**: `'http://localhost:8000/api'` (line 5)
- **Proxy**: Vite dev server proxies `/api` → `localhost:8000`

### Containerized Routing Requirements
**Problem**: Vite proxy only works in development mode. Production build needs alternative approach.

### Solutions Analysis

| Option | Pros | Cons |
|--------|------|------|
| **1. Environment Variables** | Flexible, build-time configurable | Requires env injection at runtime |
| **2. Nginx Proxy** | Container-native, no code changes | Adds nginx configuration complexity |
| **3. Relative URLs** | Simplest, works with service discovery | Requires backend accessible at `/api` |

### Selected Approach: Nginx Proxy + Environment Variable

**Implementation**:
1. **Build-time**: Set `VITE_API_BASE_URL=/api` environment variable
2. **Runtime**: Nginx configured to proxy `/api` → `backend:8000`

**Nginx Configuration**:
```nginx
location /api {
    proxy_pass http://backend:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```

**Client.js Modification Required**:
```javascript
// Current: hardcoded localhost:8000
baseURL: 'http://localhost:8000/api',

// Required: environment variable with fallback
baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api',
```

---

## 4. Backend Runtime Configuration

### CORS Configuration Analysis
**Source**: `backend/app/config.py` and `backend/app/main.py`

**Current CORS Setup**:
```python
# In main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**Settings Source**: `backend/app/config.py`
```python
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173")
```

### CORS Impact for Containerization

**Development**: `http://localhost:5173` (Vite dev server)
**Production**: Needs to support:
1. Frontend container via nginx (`http://frontend:80`)
2. External access via public IP (`http://<vm-ip>:3000`)

**Resolution**: Update `.env.production.example` and environment configuration

```env
# For containerized deployment
CORS_ORIGINS=http://frontend:80,http://localhost:3000

# Optionally for VM deployment with public IP
# CORS_ORIGINS=http://<vm-public-ip>:3000,http://frontend:80
```

### Uvicorn Command Verification
**Current**: Implicit via `uvicorn` in requirements.txt
**Required**: Explicit command for Docker `CMD`
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Working Directory**: Should be `/app` inside container, with `backend/` mounted/copied

### Health Check Endpoint
**✓ Available**: `/health` endpoint exists in `backend/app/main.py`
```python
@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}
```
**✓ Compose Healthcheck**:
```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  interval: 30s
  timeout: 10s
  retries: 3
```

---

## 5. Dependency Completeness Analysis

### Backend Dependency Audit

**File**: `backend/requirements.txt` (current)
```
fastapi>=0.115.0,<1.0.0
uvicorn[standard]>=0.32.0,<1.0.0
pydantic>=2.9.0,<3.0.0
pytest>=8.3.0,<9.0.0
httpx>=0.27.0,<1.0.0
```

### Import Analysis Against Requirements

**Sample Imports Checked**:

| File | Import | Covered by requirements.txt | Notes |
|------|--------|----------------------------|-------|
| `backend/app/main.py` | `fastapi` | ✓ | Primary dependency |
| `backend/app/main.py` | `fastapi.middleware.cors` | ✓ | Part of fastapi |
| `backend/app/config.py` | `os`, `dataclasses` | N/A | Python standard library |
| `backend/app/routes/contracts.py` | `datetime`, `typing` | N/A | Python standard library |
| `backend/app/routes/contracts.py` | `fastapi` | ✓ | Primary dependency |
| `backend/app/schemas.py` | `pydantic` | ✓ | Already included |
| `backend/app/api/*.py` | `fastapi`, `pydantic` | ✓ | Already included |
| `backend/app/services/*.py` | Standard libs only | N/A | No external dependencies |
| `backend/app/core/queue_config.py` | Standard libs only | N/A | No external dependencies |

### Missing Dependencies Found
**None**. All external imports are covered by:
1. `fastapi` (covers FastAPI and related middleware)
2. `pydantic` (covers schema validation)
3. `uvicorn` (covers ASGI server)
4. `httpx` (covers HTTP client for tests)

**Note**: `pytest` is a dev dependency but included in production image. Should be moved to dev dependencies or removed from production image via multi-stage build.

---

## 6. Persistence Impact Analysis

### Current Data Store
**Source**: `backend/app/routes/contracts.py`
```python
# In-memory dictionary store
_contracts: dict[int, ContractResponse] = _initial_contracts()
_next_id: int = 3
```

### Containerization Impact
**Critical Issue**: Data loss on container restart/redeploy

**Root Cause**: In-memory store resets to seed data on application restart

**Implications For**:
1. **Development**: Acceptable (data reset is fine)
2. **Production**: Unacceptable (contract data persistence required)

### Mitigation Strategies

| Strategy | Effort | Suitability |
|----------|--------|-------------|
| **1. Add PostgreSQL** | High | Production-ready, requires schema migration |
| **2. Add Redis** | Medium | Good for caching, not primary store |
| **3. Add SQLite with volume** | Low | Simple persistence, limited scaling |
| **4. Document the limitation** | None | Acceptable for sandbox, not production |

### Recommendation for Sprint 2
**Decision**: Document limitation and plan for Sprint 3 database addition

**Action**: Add warning to documentation and compose health checks for data persistence

---

## 7. File-Level Change Table

### New Files (Create)

| Target File | Change Type | Justification |
|-------------|-------------|---------------|
| `devops/Dockerfile.backend` | Create | Multi-stage FastAPI image definition |
| `devops/Dockerfile.frontend` | Create | Node build + nginx runtime image |
| `devops/docker-compose.yml` | Create | Orchestration for backend + frontend |
| `.dockerignore` | Create | Exclude dev artifacts from build context |
| `devops/nginx/default.conf` | Create | Nginx configuration for frontend |

### Modified Files (Update)

| Target File | Change Type | Justification |
|-------------|-------------|---------------|
| `frontend/src/api/client.js` | Minor update | Change hardcoded API URL to env variable |
| `.env.production.example` | Update | Add containerized CORS origins |
| `backend/app/config.py` | No change | Already reads from env, compatible |
| `frontend/vite.config.js` | No change | Dev config only, not used in production build |
| `package.json` (frontend) | No change | Already compatible with Node 20 |
| `backend/requirements.txt` | No change | Already complete for production |

### No Change Required (Business Logic)

| File | Reason |
|------|--------|
| `backend/app/routes/contracts.py` | Business logic preserved |
| `backend/app/api/*.py` | API implementations preserved |
| `backend/app/services/*.py` | Service logic preserved |
| `backend/app/schemas/*.py` | Data models preserved |
| `frontend/src/**/*.jsx` | UI components preserved |
| All test files | Testing preserved |

---

## 8. Implementation Recommendations

### Phase 1: Sprint 2 Containerization
1. **Create Docker artifacts** (`Dockerfile.backend`, `Dockerfile.frontend`, `docker-compose.yml`)
2. **Add `.dockerignore`** with standard patterns
3. **Update frontend client** to use environment variable for API URL
4. **Update CORS configuration** for container networking
5. **Document persistence limitation** for in-memory store

### Phase 2: Future Enhancements
1. **Add database** (PostgreSQL) for data persistence
2. **Implement multi-stage builds** to reduce image size
3. **Add health checks** and monitoring
4. **Implement CI/CD pipeline** for automated builds

### Critical Success Factors
1. **No business logic changes** - keep application behavior identical
2. **Development parity** - containerized version should match local dev
3. **Documentation** - clear instructions for building and running containers
4. **Testing** - verify containerized endpoints work as expected

---

## Appendix: Conflicting BRD Values Resolution

### Python Version
- **BRD References**: 3.11 and 3.12
- **Decision**: Use `python:3.12-alpine`
- **Reason**: Latest stable, best Alpine support, compatible with requirements

### Node Version
- **BRD References**: 18 and 20
- **Decision**: Use `node:20-alpine`
- **Reason**: Current LTS, full ES modules support

### Frontend Ports
- **BRD References**: 5173 (dev), 3000, 80 (prod)
- **Decision**: 80 (container) → 3000 (host)
- **Reason**: Standard web port internally, non-privileged port externally

### Backend Port
- **Consistent**: 8000 across all references
- **No change required**

---

**End of Containerization Change Impact Mapping**