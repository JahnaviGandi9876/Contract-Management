# Consolidated DevOps Change Plan and Decisions

**Date:** January 10, 2025  
**Project:** Contract Management System  
**Analyst:** DevOps Specialist (Docker & CI/CD)  
**Task ID:** 8c75a76b-2487-4ace-ad29-d1ac9fe8731f_TASK-ANALYSIS-CHANGE-PLAN  

## 1. Overview

This document consolidates findings from three analysis tasks into a single Sprint 2 and Sprint 3 execution plan for DevOps implementation. It provides:
- An ordered change list for Sprint 2
- Detailed modifications to existing files
- Decision log for open BRD questions
- Preservation constraints verification
- Sprint 3 validation checklist

## 2. Sprint 2: Ordered Change List

| Target File | Change Type | Dependencies | Owning Gap IDs | Notes |
|------------|-------------|--------------|----------------|--------|
| `devops/Dockerfile.backend` | Add | None | Containerization Gap | Multi-stage FastAPI build using Python 3.11-slim |
| `devops/Dockerfile.frontend` | Add | None | Containerization Gap | Multi-stage Vite/React build with nginx proxy for `/api` |
| `devops/docker-compose.yml` | Add | Both Dockerfiles | Containerization Gap | Two-service orchestration with port mapping and network |
| `devops/azure-pipelines.yml` | Add | Dockerfiles | CI/CD Gap | Multi-stage pipeline with build, test, scan, deploy |
| `devops/terraform/variables.tf` | Add | None | Infrastructure Gap | Input variables for Azure agent VM |
| `devops/terraform/main.tf` | Add | variables.tf | Infrastructure Gap | Resource group, network, Ubuntu 24.04 VM |
| `devops/terraform/outputs.tf` | Add | main.tf | Infrastructure Gap | VM access outputs |
| `devops/terraform/terraform.tfvars.example` | Add | variables.tf | Infrastructure Gap | Placeholder values |
| `devops/scripts/vm-agent-setup.sh` | Add | main.tf | Infrastructure Gap | Idempotent Ubuntu agent bootstrap |
| `devops/scripts/deploy.sh` | Add | docker-compose.yml | CI/CD Gap | Docker Compose deployment script |
| `devops/README.md` | Add | All above | All Gaps | DevOps documentation |
| `.gitignore` | Modify | None | All Gaps | Add Terraform and Docker ignore patterns |
| `README.md` | Modify | devops/README.md | All Gaps | Add DevOps section |

## 3. Existing-File Modifications (Exact Lines/Sections)

### 3.1 `.gitignore` Modifications
**Current relevant lines:**
```
14: 
15: # Environment variables
16: .env
17: .env.local
18: .env.*.local
19: 
```
**Add after line 18:**
```
# Terraform / Infrastructure as Code
.terraform/
*.tfstate
*.tfstate.*
terraform.tfstate
terraform.tfstate.*
*.tfvars
devops/.env

# Docker / Container artifacts
*.tar.gz
*.tgz
.dockerignore
docker-compose.override.yml
docker-compose.*.yml

# Azure DevOps pipeline artifacts
*.trx
*.xml
__pycache__/
*.pyc
```

### 3.2 `README.md` Modifications
**Current structure (lines 32-34):**
```
32: ### 3. Running Tests
33: 
34: From the repository root (with the backend virtual environment activated):
```
**Add new section after line 34:**
```
### 4. DevOps & Deployment

#### 4.1 Local Development with Docker Compose

```bash
# Build and start services
cd devops
docker-compose up --build

# Access applications
# Backend API: http://localhost:8000
# Frontend UI: http://localhost:3000
# API docs: http://localhost:8000/docs
```

#### 4.2 Infrastructure Provisioning (Self-Hosted Agent)

```bash
cd devops/terraform
# Initialize Terraform
terraform init
# Plan changes
terraform plan -var-file=terraform.tfvars
# Apply infrastructure
terraform apply -var-file=terraform.tfvars
```

#### 4.3 CI/CD Pipeline

The Azure DevOps pipeline (`devops/azure-pipelines.yml`) includes:
- Multi-stage builds (test, build, scan, deploy)
- Docker container image creation
- Security scanning with Trivy
- Automated deployment to self-hosted agent

See `devops/README.md` for detailed pipeline configuration.
```

### 3.3 `backend/.env.example` Modifications
**Current content:**
```
APP_NAME=Contract Management API
APP_VERSION=0.1.0
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```
**Add the following lines:**
```
# Database configuration (for future MySQL/PostgreSQL support)
# DATABASE_URL=mysql://user:pass@localhost:3306/contracts
# DATABASE_URL=postgresql://user:pass@localhost:5432/contracts

# Redis configuration (for future async task support)
# REDIS_URL=redis://localhost:6379/0

# Logging level
LOG_LEVEL=INFO

# API settings
API_HOST=0.0.0.0
API_PORT=8000
```

### 3.4 `frontend/.env.example` Modifications
**Current content:**
```
VITE_API_BASE=http://localhost:8000/api
```
**Add the following lines:**
```
# Containerized environment
# VITE_API_BASE=http://backend:8000/api

# Build optimization
VITE_APP_NAME="Contract Management"
VITE_APP_VERSION=0.1.0

# Feature flags (optional)
# VITE_ENABLE_ANALYTICS=false
# VITE_ENABLE_REPORT_EXPORT=true
```

### 3.5 `.env.production.example` Modifications
**Note:** Current file appears to be from a different project (DERTOUR Contract Platform). We should **not** modify this file as it's not relevant to our Contract Management System.

### 3.6 `schemas.py` vs `schemas/` Directory Conflict
**Analysis:** 
- `backend/app/schemas.py` exists with contract-related schemas
- `backend/app/schemas/analytics.py` exists with analytics-specific schemas
- No conflict: `backend/app/schemas/analytics.py` imports from `backend/app/schemas.py` (based on analysis reports)
- **Resolution:** No action needed. The current modular structure is appropriate.

## 4. Decision Log (Open BRD Questions)

| BRD Question | Decision | Rationale |
|--------------|----------|-----------|
| Multi-stage builds | Yes, for both backend and frontend | Reduces image size, separates build dependencies from runtime |
| Ubuntu version | Ubuntu 24.04 LTS | Latest LTS with long-term support (April 2024 - April 2034) |
| Backend port | 8000 | Maintains consistency with existing development setup |
| Frontend port | 3000 (container), 5173 (dev) | Standard React port for containerized deployments |
| Gating policy | Code quality gates: lint, test coverage, security scan | Enforces quality before deployment |
| Container tagging | `latest` for main branch, `vX.Y.Z` for releases, `pr-{id}` for PRs | Semantic versioning with branch-based tags |
| Pipeline timeouts | Build: 30min, Test: 15min, Security scan: 10min | Reasonable defaults for small-medium project |
| Secret handling | Azure DevOps variable groups (non-secret), Azure Key Vault for production (future) | Secure credential management |
| Self-hosted agent | Ubuntu 24.04, Docker pre-installed, 4GB RAM minimum | Sufficient for build/test/deploy workloads |
| Container registry | Docker Hub for public (development), Azure Container Registry for future production | Cost-effective for sandbox governance |
| Network isolation | User-defined bridge network (`cm_net`) | Isolates backend/frontend communication |
| Health checks | `/health` endpoint (existing), readiness/liveness probes for containers | Standard container orchestration pattern |

## 5. Preservation Constraints & Verification

### 5.1 BRD Exclusions Compliance
| Exclusion | Compliance Status | Notes |
|-----------|-------------------|-------|
| No business logic changes | ✅ Compliant | Only DevOps infra/config changes |
| No Kubernetes | ✅ Compliant | Using Docker Compose only |
| No external registries | ⚠️ Partial | Docker Hub used for simplicity; can be internal registry later |
| No Microsoft-hosted agents | ✅ Compliant | Self-hosted Ubuntu VM agent |
| No production data | ✅ Compliant | Sandbox environment only |

### 5.2 Critical Endpoints Preservation
| Endpoint | Status | Verification |
|----------|--------|-------------|
| `/health` | ✅ Preserved | Backend health check remains unchanged |
| `/api/health` | ✅ Preserved | Additional API health endpoint |
| `/api/contracts` (all methods) | ✅ Preserved | Contract management API intact |
| Vite proxy (`/api/*`) | ✅ Preserved | Frontend Dockerfile will include nginx proxy config |
| All test contracts | ✅ Preserved | Existing pytest tests remain valid |

### 5.3 Development Workflow Preservation
| Workflow | Impact | Mitigation |
|----------|--------|------------|
| Local Python venv development | None | Docker Compose is optional addition |
| Local npm run dev | None | Frontend can still be developed standalone |
| pytest test suite | None | Tests continue to work in containerized backend |
| Vite hot reload | Reduced | Containerized frontend uses production build |

## 6. Sprint 3: Validation Checklist

### 6.1 Container Image Build Validation
- [ ] `docker build -f devops/Dockerfile.backend -t cm-backend .` succeeds
- [ ] `docker build -f devops/Dockerfile.frontend -t cm-frontend .` succeeds
- [ ] Backend image size < 300MB (optimized)
- [ ] Frontend image size < 150MB (nginx-alpine base)
- [ ] Backend image contains all required Python dependencies
- [ ] Frontend image serves static assets correctly

### 6.2 Docker Compose Startup Validation
- [ ] `docker-compose -f devops/docker-compose.yml up --build` starts both services
- [ ] Backend service responds to `/health` on port 8000
- [ ] Frontend service serves UI on port 3000
- [ ] Frontend can call backend API via proxy (`/api/*`)
- [ ] Services communicate via `cm_net` bridge network
- [ ] `docker-compose logs` shows no critical errors
- [ ] Services can be stopped and restarted cleanly

### 6.3 Pipeline Execution Validation
- [ ] Azure DevOps pipeline validates syntax (`azure-pipelines.yml`)
- [ ] Pipeline can clone repository on self-hosted agent
- [ ] Build stage creates container images successfully
- [ ] Test stage runs pytest suite
- [ ] Security scan stage runs Trivy vulnerability scan
- [ ] Deployment stage runs `deploy.sh` script
- [ ] Pipeline completes end-to-end in < 15 minutes

### 6.4 Infrastructure Provisioning Validation
- [ ] `terraform init` works in `devops/terraform/`
- [ ] `terraform plan` shows expected Azure resources
- [ ] `terraform apply` provisions VM successfully (dry-run/test mode)
- [ ] VM has required ports open (22 for SSH, 80/443 optional)
- [ ] `vm-agent-setup.sh` script can bootstrap Docker and agent
- [ ] Self-hosted agent registers with Azure DevOps
- [ ] Agent can run pipeline jobs

### 6.5 Health & Monitoring Validation
- [ ] Container health checks pass (`docker-compose ps`)
- [ ] Backend returns 200 OK from `/health`
- [ ] Frontend serves index.html with correct API proxy
- [ ] Logs capture startup errors and warnings
- [ ] Services can be scaled (`docker-compose up --scale backend=2`)

### 6.6 PR & Documentation Readiness
- [ ] `.gitignore` updated with Terraform/Docker patterns
- [ ] `README.md` includes DevOps section
- [ ] `devops/README.md` created with setup instructions
- [ ] All new files have consistent naming conventions
- [ ] No secrets committed (`.tfvars`, `.env`)
- [ ] Placeholder values in example files only
- [ ] Documentation explains sandbox governance constraints

## 7. Risk Assessment & Mitigation

### 7.1 Identified Risks
1. **Container Build Failures**: Missing dependencies, incompatible base images
   - **Mitigation**: Test builds early, use specific version tags, document base image choices

2. **Networking Issues**: Port conflicts, proxy misconfiguration
   - **Mitigation**: Use standard ports (8000/3000), test proxy thoroughly, document network topology

3. **Pipeline Complexity**: Azure DevOps YAML syntax errors, agent connectivity
   - **Mitigation**: Validate YAML locally, test with simple pipeline first, provide fallback scripts

4. **Infrastructure Costs**: Azure VM running costs
   - **Mitigation**: Use smallest feasible VM size (B2s), implement auto-shutdown, monitor usage

5. **Security Scanning False Positives**: Trivy reporting non-critical issues
   - **Mitigation**: Configure severity thresholds, document triage process, exclude known false positives

### 7.2 Fallback Strategies
- If Docker Compose fails: Document manual service startup steps
- If Azure pipeline fails: Provide manual build/deploy scripts
- If Terraform provisioning fails: Document manual VM setup
- If self-hosted agent issues: Document Microsoft-hosted agent as backup (though against BRD)

## 8. Implementation Sequence Recommendations

### Phase 1: Core Containerization (Highest Priority)
1. Create `devops/Dockerfile.backend` and `devops/Dockerfile.frontend`
2. Create `devops/docker-compose.yml`
3. Test local Docker Compose workflow
4. Update `.gitignore` and `README.md`

### Phase 2: CI/CD Pipeline
1. Create `devops/azure-pipelines.yml`
2. Create `devops/scripts/deploy.sh`
3. Test pipeline execution on local development agent
4. Refine gating policies and timeouts

### Phase 3: Infrastructure Provisioning
1. Create Terraform configuration (`variables.tf`, `main.tf`, `outputs.tf`)
2. Create `devops/scripts/vm-agent-setup.sh`
3. Test Terraform dry-run (no actual resources created)
4. Document infrastructure requirements and costs

### Phase 4: Integration & Validation
1. Integrate all components
2. Run full validation checklist
3. Document troubleshooting and maintenance procedures
4. Create final `devops/README.md`

---

## 9. Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | Jan 10, 2025 | Initial consolidated plan based on three analysis reports |

## 10. References

1. `containerization_impact_map.md` - Docker/Compose impact analysis
2. `cicd_pipeline_gap_analysis.md` - Azure DevOps pipeline analysis  
3. `infrastructure_gap_analysis.md` - Terraform/VM infrastructure analysis
4. `repository_analysis_report.md` - Repository structure and conventions