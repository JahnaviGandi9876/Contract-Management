# Infrastructure Gap Analysis Report - Contract Management System

## Executive Summary
This report analyzes the infrastructure requirements for the Contract Management System DevOps implementation. The analysis identifies gaps between existing repository state and target infrastructure components, resolves BRD inconsistencies, and provides recommendations for implementing Terraform configuration, VM agent setup scripts, and deployment automation.

## Repository Context
**Project Type**: Brownfield (existing Python FastAPI backend + React/Vite frontend)

**Current State**: 
- No existing infrastructure code
- Basic application structure with backend (FastAPI) and frontend (React/Vite)
- Manual/local development environment only
- No containerization or CI/CD pipelines

## BRD Inconsistencies Resolutions

### 1. Ubuntu Image Selection
**BRD Inconsistency**: Pairs offer `0001-com-ubuntu-server-jammy` (22.04) with sku `24_04-lts` (invalid combination)

**Resolution**: Select **Ubuntu 22.04 LTS** with correct publisher/offer/sku:
- Publisher: `Canonical`
- Offer: `0001-com-ubuntu-server-jammy`
- SKU: `22_04-lts-gen2`

**Rationale**: 
- Ubuntu 22.04 LTS is a stable, widely supported version with long-term support until April 2027
- Aligns with integration map's statement about "Ubuntu 22.04"
- Has extensive Azure Marketplace availability and documentation

### 2. Script Path Standardization
**BRD Inconsistency**: Multiple script path references (`vm-agent-setup.sh`, `agent-setup.sh`, `deploy.sh`, `scripts/deploy.sh`)

**Resolution**: Establish canonical paths:
- `devops/scripts/vm-agent-setup.sh` - VM bootstrap script
- `devops/scripts/deploy.sh` - Application deployment script

**Implementation**: Remove all duplicate references and establish these as the only canonical paths.

### 3. Network Security Group (NSG) Requirements

**Required Ports Analysis**:
Based on application containerization requirements:

| Port | Protocol | Purpose | Source Restriction | Notes |
|------|----------|---------|-------------------|-------|
| 22 | TCP | SSH Administration | `var.ssh_source_cidr` | Restricted to specific CIDR |
| 80 | TCP | Frontend Web Access | `0.0.0.0/0` (Internet) | HTTP access for React app |
| 443 | TCP | Frontend HTTPS Access | `0.0.0.0/0` (Internet) | Optional for production |
| 8000 | TCP | Backend API | `var.ssh_source_cidr` OR internal network | API access |
| 3000 | TCP | Development Frontend | Deny (explicit deny) | Dev port not needed in prod |
| 3389 | TCP | RDP Access | Deny (explicit deny) | Windows RDP not needed |
| 3000-5000 | TCP | Port Range | Deny (explicit deny) | Deny test/dev port range |

**NSG Posture**: Deny-by-default with explicit allow rules
- Default inbound: DenyAll
- Default outbound: AllowAll (for package installation, agent registration)

### 4. Terraform Configuration Requirements

**Provider Configuration**:
```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}
```

**Variables Required** (in `variables.tf`):

| Variable Name | Type | Description | Sensitive | Default |
|---------------|------|-------------|-----------|---------|
| `subscription_id` | string | Azure subscription ID | true | N/A |
| `location` | string | Azure region location | false | "centralindia" |
| `resource_group_name` | string | Resource group name | false | "rg-cmbe-devops" |
| `vm_name` | string | VM instance name | false | "vm-cmbe-agent" |
| `vm_size` | string | VM SKU size | false | "Standard_B2s" |
| `admin_username` | string | Admin username | false | "devopsagent" |
| `admin_ssh_public_key` | string | SSH public key | false | "" |
| `ssh_source_cidr` | string | SSH source CIDR | false | "0.0.0.0/0" |
| `vnet_address_space` | list(string) | VNET address space | false | ["10.0.0.0/16"] |
| `subnet_address_prefix` | string | Subnet address prefix | false | "10.0.1.0/24" |
| `tags` | map(string) | Resource tags | false | `{ Environment = "Sandbox", Project = "CMBE" }` |

**Backend Configuration** (Optional): Remote Azure Storage backend for state management.

**Outputs Required** (in `outputs.tf`):
- `resource_group_name`
- `vm_name` 
- `vm_public_ip` (from azurerm_public_ip resource)
- `vm_private_ip`
- `admin_username`
- `ssh_connect_command` (formatted ssh command string)
- `nsg_name`
- `vnet_name`

### 5. Agent Bootstrap Script Requirements

**Script**: `devops/scripts/vm-agent-setup.sh`

**Idempotency Design**: Script must be safe to re-run multiple times (check existence before operations)

**Package Installation Requirements**:
1. System updates and base packages: `apt update && apt upgrade -y`
2. Docker Engine installation: Using Docker's official repository
3. Docker Compose plugin: Via apt package `docker-compose-plugin`
4. Development tools: `git`, `curl`, `jq`, `unzip`, `python3`, `python3-pip`
5. Azure DevOps agent dependencies: `libssl-dev`, `ca-certificates`

**Key Operations**:
1. Create dedicated service user (`devopsagent`)
2. Add user to `docker` group for Docker socket access
3. Configure Docker daemon (storage driver, log rotation)
4. Install Azure DevOps agent binary
5. Register agent to pool `agent_cmbe_name` using Personal Access Token (PAT)
6. Configure agent as systemd service with auto-restart
7. Set up logging and monitoring

**Error Handling**:
- Exit on first critical error (`set -euo pipefail`)
- Log all operations with timestamps
- Retry logic for network-dependent operations (apt, Docker install)
- Cleanup functions for interrupted execution

**Systemd Service Configuration**:
```ini
[Unit]
Description=Azure DevOps Agent
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=simple
User=devopsagent
Environment=AGENT_ALLOW_RUNASROOT=1
ExecStart=/home/devopsagent/agent/bin/runsvc.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 6. Deployment Script Requirements

**Script**: `devops/scripts/deploy.sh`

**Operations**:
1. Build context validation (check for required files)
2. Docker image builds: `docker compose build`
3. Application deployment: `docker compose up -d --build`
4. Health check wait loop (polling `/health` endpoints)
5. Rollback procedure on failure
6. Log collection and output

**Health Check Strategy**:
```bash
# Backend health check
curl -f http://localhost:8000/health || exit 1

# Frontend health check (via nginx)
curl -f http://localhost:80 || exit 1
```

**Rollback Mechanism**:
- On deployment failure, roll back to previous container version
- Keep previous Docker Compose configuration
- Log all deployment attempts for audit trail

**Idempotency**: Script can be re-run safely (checks container status before operations)

## Containerization Port Requirements Analysis

Based on repository analysis:

**Backend Service**:
- Application: FastAPI Python backend
- Port: 8000 (from typical FastAPI defaults)
- Health endpoint: `/health` and `/api/health`
- API base path: `/api/*`

**Frontend Service**:
- Application: React/Vite development server
- Production port: 80 (served via nginx)
- Development port: 3000 (not exposed in production)
- API proxy: `/api/*` → backend:8000

## Gap Analysis Summary Table

| Component | Current State | Target State | Gaps | Priority |
|-----------|---------------|--------------|------|----------|
| **VM Infrastructure** | No IaC | Terraform configuration | All Azure resources missing | High |
| **Ubuntu Image** | Not defined | Ubuntu 22.04 LTS | BRD inconsistency resolved | Medium |
| **NSG Rules** | No network security | Deny-by-default with explicit ports | Port mapping required | High |
| **Script Standardization** | Multiple inconsistent paths | Canonical paths established | Path cleanup needed | Medium |
| **Agent Bootstrap** | No automation | Idempotent setup script | Script development required | High |
| **Deployment Automation** | Manual docker commands | Automated deploy script | Health checks, rollback missing | High |
| **Terraform Configuration** | Missing | Complete variable/output setup | Provider, variables, outputs missing | High |
| **State Management** | Local only | Optional remote backend | Azure Storage backend design | Low |

## Open Decisions Requiring Stakeholder Input

### 1. Azure Subscription ID
**Decision Required**: Azure subscription identifier for deployment
**Impact**: Cannot provision resources without valid subscription
**Recommendation**: Provide via CI/CD pipeline secrets or terraform.tfvars
**Current Assumption**: Will be provided as pipeline variable `AZURE_SUBSCRIPTION_ID`

### 2. SSH Source CIDR
**Decision Required**: Which IP ranges should have SSH access to the VM
**Impact**: Security - overly permissive could expose VM
**Recommendation**: Restrict to corporate VPN/public IP ranges
**Current Assumption**: `0.0.0.0/0` (temporary for initial setup, to be restricted)

### 3. Terraform State Backend
**Decision Required**: Local vs remote state storage
**Impact**: Collaboration and state persistence
**Recommendation**: Azure Storage Account with blob container for team collaboration
**Current Assumption**: Local state for sandbox, remote for team environments

### 4. Personal Access Token (PAT) for Agent Registration
**Decision Required**: Azure DevOps PAT for agent pool registration
**Impact**: Agent cannot connect to Azure DevOps without PAT
**Recommendation**: Store in Azure Key Vault or pipeline variables
**Current Assumption**: Will be provided as `AZURE_DEVOPS_PAT` secret

### 5. SSH Public Key
**Decision Required**: SSH public key for VM authentication
**Impact**: Cannot SSH into VM without proper key
**Recommendation**: Generate new key pair or use existing
**Current Assumption**: Provided via `admin_ssh_public_key` variable

### 6. Resource Naming Conventions
**Decision Required**: Standard naming prefixes and suffixes
**Impact**: Resource organization and cost tracking
**Recommendation**: Follow Azure naming conventions with project/environment tags
**Current Assumption**: `cmbe-{resource}-{environment}` format

## Implementation Recommendations

### Phase 1: Infrastructure as Code (Sprint 2)
1. **Create Terraform configuration** (`devops/terraform/`):
   - `main.tf` - Resource definitions
   - `variables.tf` - Input variables with sensitive flags
   - `outputs.tf` - Output values for integration
   - `terraform.tfvars.example` - Example configuration

2. **Resolve Ubuntu version**: Standardize on Ubuntu 22.04 LTS

### Phase 2: Agent Automation (Sprint 3)
1. **Create bootstrap script** (`devops/scripts/vm-agent-setup.sh`):
   - Idempotent VM configuration
   - Docker and agent installation
   - Systemd service setup

2. **Create deployment script** (`devops/scripts/deploy.sh`):
   - Application deployment with health checks
   - Rollback capability
   - Logging and monitoring

### Phase 3: Integration and Security
1. **Implement NSG rules**: Restrictive security posture
2. **Configure monitoring**: Basic health checks and logging
3. **Document operational procedures**: Runbooks for common tasks

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| BRD inconsistencies causing rework | Medium | Medium | Clear documentation of decisions |
| Security misconfiguration | High | High | Security review, deny-by-default NSG |
| Agent connectivity failures | Medium | High | Retry logic, comprehensive logging |
| State drift between environments | Low | Medium | Remote state backend, version pinning |
| Dependency version conflicts | Medium | Medium | Version pinning in scripts |

## Conclusion

The infrastructure gap analysis identifies 6 key BRD inconsistencies requiring resolution and outlines comprehensive requirements for Terraform configuration, VM agent setup, and deployment automation. The recommendations prioritize security (deny-by-default NSG), idempotency (safe script re-runs), and operational readiness (health checks, logging).

Critical stakeholder decisions are identified around subscription access, security boundaries, and credential management. The phased implementation approach allows for incremental delivery while maintaining operational safety.

**Next Steps**: 
1. Implement Terraform configuration with resolved Ubuntu version
2. Create standardized script paths as documented
3. Develop agent bootstrap with idempotent operations
4. Implement deployment script with health checks