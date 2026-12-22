# Infrastructure Gap Analysis Report
**Date:** $(date +%Y-%m-%d)  
**Project:** Contract Management System  
**Analysis Scope:** Terraform, Self-Hosted Agent VM, and Deployment Automation  
**Author:** DevOps Specialist  

---

## Executive Summary

This report analyzes the infrastructure requirements for implementing DevOps automation in the Contract Management System repository. The analysis reveals significant gaps between current application state and the Business Requirements Document (BRD), particularly in containerization port mapping, Terraform configuration, and deployment automation.

## 1. Repository Structure Analysis

### Current State Assessment
- **Repository Type**: Brownsfield - Python FastAPI backend and React/Vite frontend exist
- **Containerization Status**: No Dockerfiles or docker-compose configuration present
- **CI/CD Status**: No pipeline definitions or deployment automation
- **Infrastructure Status**: No Terraform or infrastructure-as-code files
- **Security Posture**: Basic .gitignore excludes development artifacts only

### Key Observations
- Backend runs on Python FastAPI (default port 8000 assumed)
- Frontend uses Vite dev server (default port 5173)
- No exposed environment variables for infrastructure configuration
- Existing .gitignore lacks Terraform/IaC patterns
- BRD references conflicting Ubuntu versions and script paths

## 2. BRD Inconsistencies and Resolutions

### 2.1 Ubuntu Image Selection (CRITICAL)

**BRD Contradiction**: References `0001-com-ubuntu-server-jammy` (22.04) with SKU `24_04-lts` (invalid combination)

**Analysis**:
- `0001-com-ubuntu-server-jammy` corresponds to Ubuntu 22.04 LTS
- Valid SKU for 22.04: `22_04-lts-gen2`
- For Ubuntu 24.04: publisher `Canonical`, offer `0001-com-ubuntu-server-noble` or `ubuntu-24_04-lts`

**Recommendation**:
- **Select Ubuntu 22.04 LTS** for wider ecosystem support and stability
- **Publisher/Offer/SKU**: `Canonical`/`0001-com-ubuntu-server-jammy`/`22_04-lts-gen2`
- Update BRD "Ubuntu 22.04" statement to match selection

### 2.2 Script Path Standardization (HIGH)

**BRD Inconsistency**: Uses multiple conflicting script names:
- `vm-agent-setup.sh`
- `agent-setup.sh`  
- `deploy.sh`
- `scripts/deploy.sh`

**Recommendation**:
- **Canonical Paths**:
  - `devops/scripts/vm-agent-setup.sh` - VM bootstrap script
  - `devops/scripts/deploy.sh` - Application deployment script
- Eliminate all duplicate/non-canonical references in BRD

### 2.3 Network Security Group (NSG) Port Requirements

**Application Port Analysis**:
- **Backend Service** (FastAPI): Port 8000 (default)
- **Frontend Service** (Vite/Nginx): Port 80 (production), 5173 (development)
- **SSH Access**: Port 22 (restricted source CIDR)
- **Health Checks**: Port 8000/health endpoint

**NSG Rules Recommendation**:
1. **Allow SSH** (Port 22): Source restricted to admin CIDR (e.g., corporate IP range)
2. **Allow Backend API** (Port 8000): Source - Frontend service (Internal)
3. **Allow Frontend HTTP** (Port 80): Source - Internet (0.0.0.0/0)
4. **Default Deny**: All other inbound traffic

**Explicit Exclusions**:
- **Deny RDP** (Port 3389) - Not required for Ubuntu
- **Deny Development Range** (3000-5000) - Prevent accidental exposure
- **Deny All Other Ports** - Default deny posture

### 2.4 Terraform Configuration Requirements

**Provider Configuration**:
```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.85.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
```

**Variable Requirements**:
1. `subscription_id` (string, sensitive=true) - Azure subscription ID
2. `location` (string, default="centralindia") - Azure region
3. `resource_group_name` (string) - Resource group for all resources
4. `vm_name` (string) - VM instance name
5. `admin_username` (string) - SSH user
6. `admin_password` (string, sensitive=true) - SSH password (or SSH key path)
7. `vm_size` (string, default="Standard_B2s") - VM instance type
8. `ssh_source_cidr` (string) - Restricted SSH source CIDR
9. `agent_pool_name` (string) - Azure DevOps agent pool
10. `agent_pat` (string, sensitive=true) - Personal Access Token

**Output Requirements**:
1. `resource_group_name` - Created resource group
2. `vm_name` - Provisioned VM name
3. `vm_public_ip` - Public IP address for SSH
4. `vm_private_ip` - Private IP address for internal communication
5. `ssh_connect_command` - SSH connection command example
6. `agent_service_status` - Systemd service status output

**Backend Configuration (Optional)**:
```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "tfstate-rg"
    storage_account_name = "tfstatestorage"
    container_name       = "tfstate"
    key                  = "cmbe-devops.tfstate"
  }
}
```

### 2.5 Agent Bootstrap Script Requirements

**Package Installation**:
- Git (version control)
- Docker Engine (container runtime)
- Docker Compose Plugin (orchestration)
- curl, jq, unzip (utility tools)

**Docker Configuration**:
- Add `azagent` user to `docker` group
- Configure Docker daemon for TLS (optional)
- Enable Docker service startup

**Azure DevOps Agent Setup**:
- Create `azagent` service user
- Download and configure agent software
- Register to pool: `agent_cmbe_name`
- Use PAT with appropriate scopes
- Configure as systemd service (`azagent.service`)

**Idempotent Patterns**:
- Check if agent already registered
- Verify Docker group membership
- Validate prerequisite packages
- Implement retry logic for network operations
- Log all operations with timestamps

**Error Handling**:
- Exit on critical failures
- Log detailed error messages
- Clean up partial installations
- Return appropriate exit codes

### 2.6 Deployment Script Requirements

**Core Functionality**:
- Run `docker compose up -d --build`
- Use local Docker image builds
- Implement health check wait loop
- Validate all services are healthy

**Health Check Implementation**:
- Poll backend `/health` endpoint
- Verify frontend accessibility
- Set timeout and retry limits
- Provide detailed progress logging

**Rollback Mechanism**:
- On failure: `docker compose down`
- Preserve build logs for debugging
- Notify on deployment failure
- Exit with non-zero status

**Logging Requirements**:
- Timestamp all operations
- Capture Docker build output
- Log health check results
- Output final deployment status

## 3. Gap Analysis Table

| Gap ID | Category | Current State | Required State | Priority | Recommendation |
|--------|----------|---------------|----------------|----------|-----------------|
| INFRA-001 | Ubuntu Image | BRD contradiction | Clear version specification | CRITICAL | Standardize on Ubuntu 22.04 LTS |
| INFRA-002 | Script Paths | Multiple conflicting paths | Canonical paths defined | HIGH | Use devops/scripts/vm-agent-setup.sh and deploy.sh |
| INFRA-003 | NSG Rules | Undefined | Port 22 (restricted), 80, 8000 | HIGH | Implement deny-by-default with specific allows |
| INFRA-004 | Terraform Config | Non-existent | Complete IaC with variables/outputs | CRITICAL | Create terraform/{main,variables,outputs}.tf |
| INFRA-005 | Agent Bootstrap | Non-existent | Idempotent VM setup script | HIGH | Create vm-agent-setup.sh with systemd service |
| INFRA-006 | Deployment Script | Non-existent | Docker compose automation | MEDIUM | Create deploy.sh with health checks |
| INFRA-007 | .gitignore Patterns | Basic dev exclusions | Terraform/IaC patterns missing | LOW | Add .terraform/, *.tfstate, terraform.tfvars |
| INFRA-008 | Port Documentation | Implicit defaults | Explicit port mapping | MEDIUM | Document all service ports in architecture docs |
| INFRA-009 | Security Posture | Development-focused | Production security baseline | HIGH | Implement NSG, SSH restrictions, least privilege |

## 4. Open Decisions Requiring Stakeholder Input

### 4.1 Critical Decisions (Blocking)

1. **Azure Subscription ID**
   - **Question**: Which Azure subscription should be used for provisioning?
   - **Impact**: Required for all Terraform operations
   - **Recommendation**: Use sandbox/dev subscription with budget caps

2. **SSH Source CIDR Restriction**  
   - **Question**: Which IP ranges should be allowed for SSH access?
   - **Impact**: Security posture and admin access
   - **Recommendation**: Corporate IP range + VPN gateway

3. **Agent Pool Configuration**
   - **Question**: Should agent pool be `agent_cmbe_name` or follow naming convention?
   - **Impact**: Azure DevOps agent registration
   - **Recommendation**: Use descriptive name like `cmbe-self-hosted-agents`

### 4.2 Technical Decisions

1. **Ubuntu Version Selection**
   - **Options**: Ubuntu 22.04 LTS vs 24.04 LTS
   - **Decision**: **Recommend Ubuntu 22.04 LTS** (wider compatibility)

2. **VM Size Selection**
   - **Options**: Standard_B2s vs other SKUs
   - **Decision**: **Standard_B2s** adequate for sandbox/dev

3. **Authentication Method**
   - **Options**: Password vs SSH key authentication
   - **Decision**: **SSH Key** for better security (with password backup)

4. **Storage Backend for Terraform**
   - **Options**: Local state vs Azure Remote Backend
   - **Decision**: **Azure Remote Backend** for team collaboration

## 5. Implementation Recommendations

### 5.1 Phase 1: Foundation (Sprint 1)
1. Create `devops/terraform/variables.tf` with all input variables
2. Create `devops/terraform/main.tf` with resource definitions
3. Create `devops/terraform/outputs.tf` with essential outputs  
4. Create `devops/terraform/terraform.tfvars.example` with placeholders

### 5.2 Phase 2: Automation (Sprint 2)
1. Create `devops/scripts/vm-agent-setup.sh` with idempotent bootstrap
2. Create `devops/scripts/deploy.sh` with Docker compose automation
3. Update `.gitignore` with Terraform/IaC patterns
4. Create documentation for operational procedures

### 5.3 Phase 3: Integration (Sprint 3)
1. Integrate with CI/CD pipeline definitions
2. Implement health monitoring and alerts
3. Create backup and disaster recovery procedures
4. Establish change management processes

## 6. Risk Assessment

### High Risk Items
1. **BRD Inconsistencies**: Could lead to provisioning failures
2. **Missing Stakeholder Decisions**: Block implementation progress
3. **Security Posture Gaps**: Exposed services without proper NSG rules

### Mitigation Strategies
1. **Documentation First**: Resolve all BRD contradictions before implementation
2. **Stakeholder Engagement**: Schedule decision-making meetings
3. **Security by Design**: Implement NSG before any provisioning

## 7. Appendix: Technical Specifications

### Ubuntu 22.04 LTS Configuration
```
publisher: Canonical
offer: 0001-com-ubuntu-server-jammy
sku: 22_04-lts-gen2
version: latest
```

### Required Port Mapping
```
Backend API: 8000/tcp (internal to frontend)
Frontend HTTP: 80/tcp (public internet)
SSH Admin: 22/tcp (restricted source CIDR)
```

### Terraform Variable Sensitive Flags
```hcl
variable "subscription_id" {
  type        = string
  description = "Azure Subscription ID"
  sensitive   = true  # ✓
}

variable "admin_password" {
  type        = string
  description = "VM administrator password"
  sensitive   = true  # ✓
}

variable "agent_pat" {
  type        = string
  description = "Azure DevOps Personal Access Token"
  sensitive   = true  # ✓
}
```

### Agent Bootstrap Sequence
1. System updates and prerequisite installation
2. Docker Engine and Compose setup
3. Azure DevOps agent configuration
4. Systemd service registration
5. Health validation and readiness checks

---

## Conclusion

The infrastructure gap analysis reveals a comprehensive set of requirements for implementing the DevOps automation pipeline. Key priorities include resolving BRD inconsistencies, standardizing script paths, defining security posture, and implementing Terraform IaC. The recommendations provided address all identified gaps and provide a clear implementation roadmap.

**Next Actions**:
1. Secure stakeholder decisions on open items
2. Begin Phase 1 implementation (Terraform foundation)
3. Update BRD with resolved inconsistencies
4. Proceed with iterative implementation of all gaps

**Report Status**: ✅ Complete  
**Analysis Date**: $(date +%Y-%m-%d)