# Consolidated DevOps Change Plan and Decision Log
## Contract Management System - Sprint 2 & 3 Execution Plan

**Date:** $(date +%Y-%m-%d)  
**Author:** DevOps Specialist (Docker & CI/CD)  
**Purpose:** Consolidated plan for Sprint 2 (implementation) and Sprint 3 (validation) based on prior analysis reports

---

## 1. Decision Log

### 1.1 Port Configuration Decisions
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **Backend Port** | 8000 | Containerization Impact Map | FastAPI default, already configured in CORS origins |
| **Frontend Port (Production)** | 80 | Infrastructure Gap Analysis | Standard HTTP port for nginx-served builds |
| **Frontend Port (Development)** | 5173 | CI/CD Gap Analysis | Vite default dev server port |
| **SSH Port** | 22 (restricted CIDR) | Infrastructure Gap Analysis | Standard SSH with source restriction for security |
| **CORS Origins** | `["http://localhost:3000", "http://localhost:5173"]` | Repository Analysis | Already configured in backend settings |

### 1.2 Ubuntu Version Selection
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **OS Version** | Ubuntu 22.04 LTS | Infrastructure Gap Analysis | Wider ecosystem support and stability |
| **Publisher/Offer/SKU** | `Canonical`/`0001-com-ubuntu-server-jammy`/`22_04-lts-gen2` | Infrastructure Gap Analysis | Correct combination for Ubuntu 22.04 |

### 1.3 Network Security Group (NSG) Rules
| Rule | Port | Source | Action | Rationale |
|------|------|--------|--------|-----------|
| SSH Admin Access | 22 | Admin CIDR (e.g., corporate IP range) | Allow | Restricted administrative access |
| Backend API | 8000 | Frontend service (Internal) | Allow | Internal service communication |
| Frontend HTTP | 80 | Internet (0.0.0.0/0) | Allow | Public web access |
| Default Deny | All | All | Deny | Security by default |
| **Explicit Denials:** RDP (3389), Dev Range (3000-5000) | | | Deny | Prevent accidental exposure |

### 1.4 Security Scan Policy
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **Scan Blocking** | Non-blocking (initial) | CI/CD Gap Analysis | Sandbox environment, establish baseline first |
| **Semgrep SAST** | Configured with default OWASP rules | CI/CD Gap Analysis | Standard security scanning |
| **OWASP Dependency-Check** | Enabled for both backend/frontend | CI/CD Gap Analysis | Software composition analysis |

### 1.5 Terraform State Backend
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **State Storage** | Azure Remote Backend (optional) | Infrastructure Gap Analysis | Team collaboration, state persistence |
| **Local Alternative** | File-based state for single user | Infrastructure Gap Analysis | Simpler for individual development |

### 1.6 Image Tagging Strategy
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **Tag Format** | `commit-{short-sha}` | CI/CD Gap Analysis | Traceability to source commit |
| **Registry** | Local builds only | CI/CD Gap Analysis | No external registry required for sandbox |
| **Build Context** | Repository root | Containerization Impact Map | Unified source context |

### 1.7 Frontend-to-Backend Routing
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **Production Routing** | nginx proxy `/api/*` → backend:8000 | Containerization Impact Map | Standard reverse proxy pattern |
| **Development Routing** | Vite proxy config | Repository Analysis | Maintain existing development workflow |
| **Health Check Paths** | Both `/health` and `/api/health` preserved | Repository Analysis | Backward compatibility |

### 1.8 Script Path Standardization
| Decision | Final Choice | Source Report | Rationale |
|----------|-------------|---------------|-----------|
| **VM Bootstrap** | `devops/scripts/vm-agent-setup.sh` | Infrastructure Gap Analysis | Canonical location |
| **Deployment Script** | `devops/scripts/deploy.sh` | Infrastructure Gap Analysis | Canonical location |
| **No Duplicates** | Eliminate conflicting BRD references | Infrastructure Gap Analysis | Consistency |

---

## 2. Exact File Manifest

### 2.1 New Files to Create

| File Path | Change Type | Purpose | Notes |
|-----------|------------|---------|-------|
| `devops/Dockerfile.backend` | CREATE | Multi-stage FastAPI container | Build context: repository root |
| `devops/Dockerfile.frontend` | CREATE | Nginx-served React build | Build context: repository root |
| `devops/docker-compose.yml` | CREATE | Local orchestration | Services: backend, frontend on custom network |
| `devops/azure-pipelines.yml` | CREATE | CI/CD pipeline definition | Self-hosted pool, multi-stage |
| `devops/terraform/main.tf` | CREATE | Main Terraform configuration | Resource group, network, VM |
| `devops/terraform/variables.tf` | CREATE | Terraform input variables | All required inputs with descriptions |
| `devops/terraform/outputs.tf` | CREATE | Terraform outputs | VM access info, agent status |
| `devops/terraform/terraform.tfvars.example` | CREATE | Example variable values | Placeholders only, no real secrets |
| `devops/scripts/vm-agent-setup.sh` | CREATE | VM bootstrap script | Idempotent, systemd service setup |
| `devops/scripts/deploy.sh` | CREATE | Application deployment | Docker compose automation with health checks |
| `devops/README.md` | CREATE | DevOps documentation | Usage instructions, setup guide |
| `.dockerignore` | CREATE | Docker ignore patterns | Exclude unnecessary files from builds |

### 2.2 Existing Files to Modify

| File Path | Change Type | Purpose | Notes |
|-----------|------------|---------|-------|
| `.gitignore` | MODIFY | Add DevOps/IaC patterns | Terraform state, Docker/CI artifacts |
| `README.md` | MODIFY | Add DevOps section | Build, deploy, infrastructure instructions |

### 2.3 No Changes Required (Proven by Analysis)

| File Path | Change Type | Reason |
|-----------|------------|--------|
| `backend/requirements.txt` | NO CHANGE | Contains all required dependencies |
| `frontend/package.json` | NO CHANGE | Build scripts already configured |
| Any application source files | NO CHANGE | DevOps artifacts only |

---

## 3. Dependency Ordering

### Phase 1: Infrastructure Foundation (First)
1. **Terraform Configuration** (`devops/terraform/*.tf`)
   - Variables, main configuration, outputs
   - Example variable file
   - *Dependencies: None*

2. **Agent Bootstrap Script** (`devops/scripts/vm-agent-setup.sh`)
   - VM setup and Azure DevOps agent registration
   - *Dependencies: Terraform outputs (VM details)*

### Phase 2: Containerization (Second)
3. **Backend Dockerfile** (`devops/Dockerfile.backend`)
   - Multi-stage FastAPI container
   - *Dependencies: None (uses existing requirements.txt)*

4. **Frontend Dockerfile** (`devops/Dockerfile.frontend`)
   - Nginx-served React build
   - *Dependencies: None (uses existing package.json)*

5. **Docker Compose** (`devops/docker-compose.yml`)
   - Local orchestration
   - *Dependencies: Both Dockerfiles*

### Phase 3: CI/CD Pipeline (Third)
6. **Azure Pipelines** (`devops/azure-pipelines.yml`)
   - Multi-stage pipeline definition
   - *Dependencies: All container artifacts, agent script*

7. **Deployment Script** (`devops/scripts/deploy.sh`)
   - Application deployment automation
   - *Dependencies: Docker compose, health endpoints*

### Phase 4: Documentation & Hygiene (Last)
8. **README Updates** (`README.md` DevOps section)
   - Usage instructions
   - *Dependencies: All artifacts created*

9. **Git Ignore Updates** (`.gitignore`)
   - Exclude DevOps artifacts
   - *Dependencies: All artifact patterns known*

10. **DevOps README** (`devops/README.md`)
    - Detailed setup guide
    - *Dependencies: All artifacts documented*

---

## 4. Sprint Breakdown

### Sprint 2: Implementation Tasks

#### Week 1: Infrastructure & Configuration
- **Task 2.1:** Create Terraform configuration (`devops/terraform/`)
  - `variables.tf` with all required inputs
  - `main.tf` with Azure resource definitions
  - `outputs.tf` with essential outputs
  - `terraform.tfvars.example` with placeholders

- **Task 2.2:** Create agent bootstrap script (`devops/scripts/vm-agent-setup.sh`)
  - Idempotent Ubuntu 22.04 setup
  - Docker Engine and Compose installation
  - Azure DevOps agent registration
  - Systemd service configuration

- **Task 2.3:** Update `.gitignore`
  - Add Terraform patterns (`.terraform/`, `*.tfstate`)
  - Add Docker/CI artifacts
  - Add environment file exclusions

#### Week 2: Containerization
- **Task 2.4:** Create backend Dockerfile (`devops/Dockerfile.backend`)
  - Multi-stage: builder → runtime
  - Python 3.11 base image
  - Copies `backend/requirements.txt`
  - Exposes port 8000
  - Health check endpoint

- **Task 2.5:** Create frontend Dockerfile (`devops/Dockerfile.frontend`)
  - Multi-stage: node builder → nginx runtime
  - Copies `frontend/package.json`
  - Builds production bundle
  - Configures nginx proxy for `/api/*`
  - Exposes port 80

- **Task 2.6:** Create docker-compose.yaml (`devops/docker-compose.yml`)
  - Services: `backend`, `frontend`
  - User-defined bridge network
  - Volume mounts for development
  - Environment variable injection

#### Week 3: Pipeline & Automation
- **Task 2.7:** Create Azure Pipelines YAML (`devops/azure-pipelines.yml`)
  - Self-hosted pool: `agent_cmbe_name`
  - Stages: Build, Test, Security Scan, Docker Build, Compose Deploy
  - Non-blocking security scans
  - Commit-based image tagging

- **Task 2.8:** Create deployment script (`devops/scripts/deploy.sh`)
  - Docker compose automation
  - Health check wait loop
  - Rollback on failure
  - Detailed logging

#### Week 4: Documentation
- **Task 2.9:** Update README.md DevOps section
  - Build instructions
  - Deployment guide
  - Infrastructure setup
  - Troubleshooting

- **Task 2.10:** Create devops README (`devops/README.md`)
  - Artifact overview
  - Setup procedures
  - Operational guidelines

### Sprint 3: Validation & Regression Checks

#### Week 1: Test Verification
- **Task 3.1:** Verify existing pytest suite passes
  - Run `pytest test/` from container
  - Health check (`/health`, `/api/health`) validation
  - Contract API CRUD operations
  - No regression in existing functionality

- **Task 3.2:** Build and test Docker images locally
  - `docker build -f devops/Dockerfile.backend .`
  - `docker build -f devops/Dockerfile.frontend .`
  - Verify image sizes and layers
  - Test container startup and port exposure

- **Task 3.3:** Docker Compose health validation
  - `docker-compose -f devops/docker-compose.yml up -d`
  - Wait for services healthy
  - Test backend API accessibility
  - Test frontend proxy configuration
  - `docker-compose -f devops/docker-compose.yml down`

#### Week 2: Security Scan Integration
- **Task 3.4:** Configure and run security scans
  - Semgrep SAST scan (non-blocking)
  - OWASP Dependency-Check scan (non-blocking)
  - Generate scan reports as artifacts
  - Verify no pipeline failures from scans

- **Task 3.5:** Terraform validation
  - `terraform validate` on configuration
  - Format checking (`terraform fmt -check`)
  - No syntax errors
  - Variable validation

#### Week 3: Pipeline Integration
- **Task 3.6:** PR preparation and validation
  - All new files in `devops/` directory
  - No modifications to application source
  - Updated `.gitignore` and `README.md`
  - Complete documentation

- **Task 3.7:** Final validation checklist
  - All services preserve existing contracts
  - CORS configuration intact
  - Vite proxy preserved for development
  - Health endpoints functional
  - Tests pass in containerized environment

---

## 5. Risks and Open Questions

### 5.1 Identified Risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| **BRD inconsistencies** | High | Medium | Document all decisions, update BRD post-implementation |
| **Missing stakeholder decisions** | High | Medium | List explicit questions, propose defaults |
| **Security posture gaps** | Medium | Low | Implement NSG rules, restrict SSH, deny-by-default |
| **Agent environment inconsistency** | Medium | Medium | Standardized bootstrap script, version pinning |
| **Test coverage gaps** | Low | High | Preserve existing tests, expand in future sprints |
| **Pipeline complexity** | Low | High | Start simple, iterate incrementally |

### 5.2 Open Questions Requiring Stakeholder Input

1. **Azure Subscription ID**
   - *Question:* Which Azure subscription should be used for provisioning?
   - *Impact:* Required for all Terraform operations
   - *Default:* Use placeholder in example file, require real value for actual deployment
   - *Status:* **BLOCKING**

2. **SSH Source CIDR Restriction**
   - *Question:* Which IP ranges should be allowed for SSH access?
   - *Impact:* Security posture and admin access
   - *Default:* Corporate IP range + VPN gateway (examples provided)
   - *Status:* **BLOCKING**

3. **Agent Personal Access Token (PAT)**
   - *Question:* PAT with appropriate scopes for Azure DevOps agent registration
   - *Impact:* Agent setup and pipeline execution
   - *Default:* Placeholder in example file
   - *Status:* **BLOCKING**

4. **Admin CIDR for NSG Rules**
   - *Question:* Specific CIDR blocks for administrative access
   - *Impact:* SSH and management access security
   - *Default:`10.0.0.0/24` (example), require customization
   - *Status:* **BLOCKING**

5. **Agent Pool Name**
   - *Question:* Should pool be `agent_cmbe_name` or follow naming convention?
   - *Impact:* Azure DevOps agent registration
   - *Decision:* Use `agent_cmbe_name` as specified in BRD
   - *Status:* **RESOLVED**

### 5.3 Mitigation Strategies

1. **Documentation-Driven Approach**
   - Resolve all contradictions before implementation
   - Document decisions with source references
   - Update BRD post-implementation

2. **Stakeholder Engagement**
   - Schedule decision-making meetings for open questions
   - Provide clear options with recommendations
   - Establish escalation path for unresolved items

3. **Security by Design**
   - Implement NSG before any provisioning
   - Default-deny posture with explicit allows
   - Regular security scanning baseline

4. **Incremental Implementation**
   - Start with foundation, add complexity gradually
   - Validate each phase before proceeding
   - Maintain rollback capability

---

## 6. Preservation Checklist

### 6.1 Critical Functionality to Preserve

| Item | Current Implementation | Verification Method |
|------|-----------------------|-------------------|
| **`/health` endpoint** | Both `/health` and `/api/health` in `backend/app/main.py` | HTTP GET returns `{"status": "healthy"}` |
| **`/api/contracts` contract** | CRUD operations in `backend/app/routes/contracts.py` | All 5 CRUD operations functional |
| **CORS configuration** | Configured in `backend/app/main.py` with origins list | Frontend can call backend API |
| **Vite proxy (development)** | Vite development server | Frontend dev workflow unchanged |
| **Existing pytest suite** | Tests in `test/test_contracts_api.py` | `pytest test/` passes without modification |
| **Backend services** | Analytics, reports, rules, queuing services | All service imports resolve correctly |
| **Frontend routing** | React Router in `frontend/src/App.jsx` | All existing pages load correctly |
| **Environment configuration** | `.env.example` templates | Environment variables load correctly |

### 6.2 Validation Procedures

1. **Pre-Implementation Baseline**
   - Record current test results
   - Document API contract responses
   - Verify development workflow

2. **Post-Implementation Verification**
   - Run identical test suite in container
   - Compare API responses
   - Validate development experience

3. **Automated Validation Gates**
   - Health check endpoints in pipeline
   - Contract API smoke tests
   - CORS configuration verification

### 6.3 No Regression Guarantee

- **Application Code:** Zero modifications
- **API Contracts:** Identical request/response formats
- **Test Suite:** Same assertions pass
- **Development Workflow:** Alternative paths preserved
- **Configuration:** Environment variables unchanged

---

## 7. Implementation Timeline

### Sprint 2 (4 weeks): Create All Artifacts
- **Week 1-2:** Infrastructure (Terraform, agent script)
- **Week 2-3:** Containerization (Dockerfiles, compose)
- **Week 3-4:** Pipeline (Azure Pipelines, deploy script)
- **Week 4:** Documentation (README updates)

### Sprint 3 (3 weeks): Validate & Integrate
- **Week 1:** Test verification and Docker builds
- **Week 2:** Security scan integration
- **Week 3:** PR preparation and final validation

### Success Criteria
- ✅ All 12 new files created in `devops/`
- ✅ 2 existing files updated (`.gitignore`, `README.md`)
- ✅ Zero application source files modified
- ✅ All existing tests pass in containerized environment
- ✅ Security scans integrated (non-blocking)
- ✅ Complete documentation
- ✅ Ready for production-like deployment

---

## 8. References

1. **Containerization Impact Map** (`docs/reports/containerization_impact_map.md`)
2. **CI/CD Pipeline Gap Analysis** (`docs/reports/cicd_pipeline_gap_analysis.md`)
3. **Infrastructure Gap Analysis** (`docs/reports/infrastructure_gap_analysis.md`)
4. **Repository Analysis Report** (`docs/reports/repository_analysis_report.md`)
5. **Business Requirements Document** (`.agent/docs/BRD_FULL.md`)
6. **Live API Contract** (`.agent/contracts/api_contract.json`)

---

## 9. Change History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | $(date +%Y-%m-%d) | DevOps Specialist | Initial consolidated plan created |

---

**Plan Status:** ✅ Complete  
**Next Action:** Begin Sprint 2 implementation per task dependency ordering