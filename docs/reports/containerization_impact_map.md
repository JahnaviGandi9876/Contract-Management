# Containerization Impact Map - Contract Management System

**Date:** December 22, 2024  
**Analyst:** DevOps Specialist (Docker & CI/CD)  
**Task ID:** 8c75a76b-2487-4ace-ad29-d1ac9fe8731f_TASK-ANALYSIS-CONTAINER-IMPACT

## Executive Summary

This document analyzes the impact of adding Docker containerization (`Dockerfile.backend`, `Dockerfile.frontend`, and `docker-compose.yml`) to the existing Contract Management System repository. The analysis examines build context, port configurations, routing requirements, dependency completeness, and identifies files that require modifications. All proposed changes respect the BRD exclusion that no application business logic may change.

## 1. Build Context Analysis

**Current Repository Structure:**
```
/workspace/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── models/
│   │   └── core/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
└── [root files]
```

**Dockerfile Placement & Build Context:**
- **Proposed Location:** `devops/Dockerfile.backend` and `devops/Dockerfile.frontend`
- **Build Context:** Repository root (`/workspace`) - Necessary to access both `backend/requirements.txt` and `frontend/package.json`
- **Docker Compose Configuration:** 
  - `build.context: ..` (repo root)
  - `dockerfile: devops/Dockerfile.backend` / `devops/Dockerfile.frontend`

**`.dockerignore` Requirements:**
A root `.dockerignore` is recommended to exclude:
- `.git/` directory
- `node_modules/` (for both frontend and backend builds)
- `__pycache__/` and `.pytest_cache/`
- `*.log` and test artifacts
- `.env*` files (except `.env.example`)
- IDE configuration files (`.vscode/`, `.idea/`)

## 2. Port and Runtime Inconsistencies

**Current Port Configurations:**
1. **Frontend Development:** Port 5173 (Vite dev server as per `vite.config.js`)
2. **Frontend Production:** No explicit configuration found, but typical nginx serves on port 80
3. **Backend:** Port 8000 (implicit from `client.js` baseURL)

**Version Mismatches Identified:**

| Component | Current Version | Container Recommendation | Justification |
|-----------|-----------------|--------------------------|---------------|
| **Python** | Not specified in requirements.txt | Python 3.11 (alpine) | FastAPI 0.115+ compatible, stable LTS |
| **Node.js** | Not specified in package.json | Node 20 (alpine) | Current LTS version, supports Vite |
| **Frontend Port** | 5173 (dev) | 80 (nginx prod), 5173 (dev) | Standard HTTP port for production |
| **Backend Port** | 8000 | 8000 (container), expose as needed | Consistent with current API URLs |

**Proposed Consistent Configuration:**
- **Frontend Development:** Port 5173 (Vite dev) 
- **Frontend Production:** Port 80 (nginx serving built files)
- **Backend:** Port 8000 (FastAPI/uvicorn)
- **Docker Compose Network:** User-defined bridge network (e.g., `cm_net`)
- **Base Images:** `python:3.11-alpine` (backend), `node:20-alpine` (frontend)

## 3. Frontend to Backend Routing Analysis

**Current Configuration (`frontend/src/api/client.js`):**
```javascript
const apiClient = axios.create({
  baseURL: 'http://localhost:8000/api',
  // ...
});
```

**Vite Proxy Configuration (`frontend/vite.config.js`):**
```javascript
proxy: {
  "/api": {
    target: process.env.VITE_API_PROXY_TARGET || "http://localhost:8000",
    changeOrigin: true,
  },
},
```

**Containerization Impact:**

**Development Mode (Vite Proxy):**
- Vite proxy only works in development mode (npm run dev)
- Requires `VITE_API_PROXY_TARGET` environment variable to point to backend service
- In multi-container setup: `VITE_API_PROXY_TARGET=http://backend:8000`

**Production Mode (nginx):**
- Nginx must proxy `/api` requests to backend service
- Required nginx configuration:
  ```nginx
  location /api/ {
    proxy_pass http://backend:8000/api/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
  }
  ```
- Frontend can use relative URLs (`/api/...`) which nginx will proxy

**Recommendation:**
1. **Development:** Use Vite proxy with `VITE_API_PROXY_TARGET` env var
2. **Production:** Configure nginx to proxy `/api` to backend service
3. **Client Configuration:** Keep current relative URL approach, works in both modes when properly proxied

## 4. Backend Runtime Analysis

**CORS Configuration (`backend/app/config.py`):**
```python
cors_origins: tuple[str, ...] = tuple(
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
)
```

**Containerization Impact:**
- **Current:** Only allows `localhost:5173` and `127.0.0.1:5173`
- **Required for Containers:** Add frontend container hostname/IP
- **Production (VM Deployment):** Add VM public IP address

**Proposed CORS Configuration:**
```bash
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://frontend:5173,${VM_PUBLIC_IP}
```

**Uvicorn Command Verification:**
- **Working Directory:** `backend/` (based on repository structure)
- **Application Path:** `app.main:app` (confirmed in `backend/app/main.py`)
- **Command:** `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload` (dev) / `--workers 4` (prod)

**Health Check Endpoint:**
- `/health` endpoint exists in `backend/app/main.py`
- Suitable for Docker Compose healthcheck:
  ```yaml
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
    interval: 30s
    timeout: 10s
    retries: 3
  ```

## 5. Dependency Completeness Analysis

**Backend Requirements (`backend/requirements.txt`):**
```txt
fastapi>=0.115.0,<1.0.0
uvicorn[standard]>=0.32.0,<1.0.0
pydantic>=2.9.0,<3.0.0
pytest>=8.3.0,<9.0.0
httpx>=0.27.0,<1.0.0
```

**Import Analysis Across Modules:**

| Module | Imports Used | Covered in requirements.txt | Missing Dependencies |
|--------|--------------|-----------------------------|----------------------|
| `backend/app/api/analytics.py` | `fastapi`, `pydantic` | ✅ FastAPI, Pydantic | None |
| `backend/app/api/reports.py` | `fastapi`, `pydantic` | ✅ FastAPI, Pydantic | None |
| `backend/app/api/rules.py` | `fastapi`, `pydantic` | ✅ FastAPI, Pydantic | None |
| `backend/app/config.py` | `os`, `dataclasses` | ✅ Python stdlib | None |
| `backend/app/core/queue_config.py` | `enum`, `dataclasses` | ✅ Python stdlib | None |
| `backend/app/models/document_processing_job.py` | `datetime`, `uuid`, `pydantic` | ✅ Pydantic | None |
| `backend/app/routes/contracts.py` | `fastapi`, `pydantic` | ✅ FastAPI, Pydantic | None |
| `backend/app/services/*` | `logging`, `random` | ✅ Python stdlib | None |

**Critical Missing Dependencies:**
1. **CORS Middleware:** `fastapi.middleware.cors` requires FastAPI but no additional package
2. **Environment Management:** No `.env` file loading library (python-dotenv recommended)
3. **Production Gunicorn:** For production deployment with multiple workers

**Recommendation:**
```txt
# Add to backend/requirements.txt
python-dotenv>=1.0.0,<2.0.0
gunicorn>=21.0.0,<22.0.0  # For production deployment
```

## 6. Persistence Considerations

**Current Storage Implementation:**
- In-memory store in `backend/app/routes/contracts.py`
- Data reset on application restart
- No persistent database integration

**Containerization Impact:**
- **Data Loss on Redeploy:** All contract data lost when containers restart/redeploy
- **Stateless Design:** Current architecture designed as stateless
- **No Volume Requirements:** No persistent storage needed for current implementation

**Recommendation:**
1. **Short-term:** Accept data loss on redeploy (sandbox acceptable)
2. **Medium-term:** Add PostgreSQL/Redis container with volumes for persistence
3. **Current Impact:** No changes needed to Docker configuration for persistence

## 7. File-Level Change Impact Table

### New Files to Create

| File Path | Change Type | Justification |
|-----------|-------------|---------------|
| `devops/Dockerfile.backend` | Create | Backend container definition |
| `devops/Dockerfile.frontend` | Create | Frontend container definition |
| `devops/docker-compose.yml` | Create | Multi-container orchestration |
| `.dockerignore` | Create | Exclude unnecessary files from build context |
| `backend/.env.example` (update) | Modify | Add container-specific CORS and connection settings |

### Existing Files Requiring Modification

| File Path | Change Type | Justification |
|-----------|-------------|---------------|
| `backend/requirements.txt` | Modify | Add missing dependencies: `python-dotenv`, `gunicorn` |
| `backend/app/config.py` | Modify | Update CORS_ORIGINS default to include container hostnames |
| `frontend/package.json` | No change | Already compatible with Node 20 |
| `frontend/vite.config.js` | No change | Proxy configuration works with env variable |
| `frontend/src/api/client.js` | No change | Relative URLs work with nginx proxy |
| `backend/app/main.py` | No change | Health endpoint exists and is usable |
| `.agent/docs/BRD_FULL.md` | No change | No business logic modifications |

### Environment Variables Required

| Variable | Default (Dev) | Container Value | Purpose |
|----------|---------------|-----------------|---------|
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | `http://localhost:5173,http://127.0.0.1:5173,http://frontend:5173` | Allow frontend container access |
| `VITE_API_PROXY_TARGET` | `http://localhost:8000` | `http://backend:8000` | Vite proxy target in container network |
| `APP_NAME` | `Contract Management API` | Same | Application identification |
| `APP_VERSION` | `0.1.0` | Same | Version tracking |

## 8. Implementation Recommendations

**Phase 1 - Local Development Containers:**
1. Create `devops/Dockerfile.backend` with Python 3.11-alpine
2. Create `devops/Dockerfile.frontend` with Node 20-alpine + nginx for production build
3. Create `devops/docker-compose.yml` with backend and frontend services
4. Update `backend/requirements.txt` with missing dependencies
5. Add `.dockerignore` to root

**Phase 2 - Configuration Updates:**
1. Update `backend/app/config.py` CORS origins for container networking
2. Create/update `backend/.env.example` with container-aware defaults
3. Document container-specific environment variables

**Phase 3 - Testing & Validation:**
1. Test `docker-compose up --build` from repository root
2. Verify frontend can reach backend via `/api` proxy
3. Validate health checks work for orchestration
4. Confirm data persistence expectations (stateless)

## 9. Risk Assessment

| Risk Area | Severity | Mitigation |
|-----------|----------|------------|
| **Dependency Missing** | High | Add `python-dotenv` and `gunicorn` to requirements.txt |
| **CORS Configuration** | Medium | Update default CORS_ORIGINS to include container hostnames |
| **Port Conflicts** | Low | Use explicit port mappings in docker-compose.yml |
| **Build Context Errors** | Medium | Create `.dockerignore` to exclude large/unnecessary files |
| **Routing Failures** | High | Test nginx proxy configuration thoroughly |
| **Data Loss** | High | Document stateless nature and data loss on restart |

## 10. Conclusion

The containerization of the Contract Management System requires minimal changes to application code but significant additions to the DevOps infrastructure. The primary impacts are:

1. **Build Context:** Dockerfiles must use repository root as context
2. **Configuration:** Environment variables must be updated for container networking
3. **Dependencies:** Additional packages required for production deployment
4. **Routing:** Nginx must proxy `/api` requests to backend service
5. **CORS:** Origins must include container hostnames

All proposed changes respect the BRD exclusion against modifying application business logic, focusing instead on operational and configuration changes necessary for containerized deployment.