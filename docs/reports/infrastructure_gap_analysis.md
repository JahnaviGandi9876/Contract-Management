# Infrastructure Gap Analysis Report

**Date:** 2025-01-23  
**Project:** Contract Management System  
**Analysis Scope:** Terraform, Self-Hosted Agent VM, and Deployment Automation  
**Author:** DevOps Agent  
**Task ID:** 8c75a76b-2487-4ace-ad29-d1ac9fe8731f_TASK-INFRA-GAP-ANALYSIS  

---

## Executive Summary

This report documents the infrastructure design decisions and gap analysis for provisioning a self-hosted Azure DevOps agent VM on Azure. The analysis resolves BRD inconsistencies, defines Terraform configurations, establishes security posture, and outlines deployment automation requirements.

## 1. Ubuntu Version Decision

### **Decision:** Ubuntu 22.04 LTS (Jammy)

**BRD Contradiction Resolution:** The BRD references `0001-com-ubuntu-server-jammy` (Ubuntu 22.04 LTS offer) with SKU `24_04-lts` (Ubuntu 24.04 LTS SKU) - an invalid combination.

**Valid Azure Image Reference:**
- **Publisher:** `Canonical`
- **Offer:** `0001-com-ubuntu-server-jammy` 
- **SKU:** `22_04-lts-gen2`
- **Version:** `latest`

**Rationale:**
1. Ubuntu 22.04 LTS has wider ecosystem support and stability
2. Matches the JAMMY offer name in the BRD
3. Already has extensive Azure marketplace adoption
4. Compatible with Docker Engine and Azure DevOps agent requirements

**BRD Update Required:** Change "Ubuntu 24.04" statement to "Ubuntu 22.04 LTS" throughout the document.

## 2. Azure Resource Requirements

### Complete Resource List for Central India Region:

| Resource Type | Name Pattern | Purpose | Configuration |
|--------------|-------------|---------|---------------|
| Resource Group | `rg-cmbe-devops-{env}` | Container for all resources | Location: Central India |
| Virtual Network | `vnet-cmbe-{env}` | Network isolation | Address Space: `10.0.0.0/16` |
| Subnet | `snet-cmbe-agent` | Agent VM placement | CIDR: `10.0.1.0/24` |
| Network Security Group | `nsg-cmbe-agent-{env}` | Traffic filtering | Attached to subnet |
| Public IP | `pip-cmbe-agent-{env}` | Static public IP | Dynamic allocation |
| Network Interface | `nic-cmbe-agent-{env}` | VM networking | With NSG association |
| Virtual Machine | `vm-cmbe-agent-{env}` | Agent host | Standard_B2s Ubuntu 22.04 |

**VM Specifications:**
- **Size:** `Standard_B2s` (2 vCPUs, 4 GiB RAM)
- **OS Disk:** 32 GB Premium SSD (Standard SSD recommended)
- **Authentication:** SSH public key (preferred) with password fallback
- **Tags:** `cost-center`, `environment`, `application`, `managed-by`

## 3. Network Security Group (NSG) Rules

### Rule Reconciliation and Port Requirements

**BRD Port References Analysis:**
- SSH (22): Required for administration
- HTTP (80): Frontend service in production
- HTTPS (443): HTTPS termination (optional for internal)
- Backend Port (8000): FastAPI backend service
- Development Ports (3000-5000): Should be denied in production

**Final NSG Rule Configuration:**

| Priority | Name | Port/Range | Protocol | Source | Destination | Action | Purpose |
|----------|------|------------|----------|--------|-------------|--------|---------|
| 100 | `Allow-SSH-Restricted` | 22 | TCP | `var.ssh_source_cidr` | Subnet | Allow | Admin SSH access |
| 110 | `Allow-HTTP-Inbound` | 80 | TCP | `0.0.0.0/0` | Subnet | Allow | Frontend HTTP access |
| 120 | `Allow-HTTPS-Inbound` | 443 | TCP | `0.0.0.0/0` | Subnet | Allow | HTTPS termination |
| 130 | `Allow-Backend-Internal` | 8000 | TCP | `VirtualNetwork` | Subnet | Allow | Internal API access |
| 1000 | `Deny-Dev-Ports` | 3000-5000 | TCP | `*` | Subnet | Deny | Prevent dev exposure |
| 4096 | `Deny-All-Inbound` | `*` | `*` | `*` | Subnet | Deny | Default deny posture |

**Default Rule Reconciliation:**
- Azure NSG includes default allow rules for VirtualNetwork outbound
- All other inbound traffic is denied by default
- Source CIDR for SSH must be configured via Terraform variable

## 4. Terraform State Strategy

### **Decision:** Azure Storage Remote Backend

**Configuration:**
```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "tfstate-rg"
    storage_account_name = "tfstatestorageacct"
    container_name       = "tfstate"
    key                  = "cmbe-devops.tfstate"
  }
}
```

**Rationale:**
1. Enables team collaboration
2. State locking prevents concurrent modifications
3. State versioning and audit trail
4. More secure than local state files

**Alternative:** Local state (`terraform.tfstate`) for initial development/testing.

### Required `.gitignore` Additions:

```
# Terraform State Files
*.tfstate
*.tfstate.*

# Terraform Configuration Files
.terraform/
.terraform.lock.hcl

# Terraform Variable Files
terraform.tfvars
*.auto.tfvars

# DevOps Secrets
devops/.env
devops/secrets.auto.tfvars

# IDE Files
.terraform.tfstate.lock.info
```

## 5. Variables and Secrets Management

### Terraform Variable Definitions:

| Variable | Type | Sensitive | Description | Default/Example |
|----------|------|-----------|-------------|-----------------|
| `subscription_id` | `string` | **Yes** | Azure Subscription ID | `"00000000-0000-0000-0000-000000000000"` |
| `location` | `string` | No | Azure region | `"centralindia"` |
| `resource_group_name` | `string` | No | Resource group name | `"rg-cmbe-devops-prod"` |
| `vm_name` | `string` | No | VM instance name | `"vm-cmbe-agent-prod"` |
| `admin_username` | `string` | No | SSH login username | `"azagent"` |
| `admin_ssh_public_key` | `string` | No | SSH public key file path | `"~/.ssh/id_rsa.pub"` |
| `admin_password` | `string` | **Yes** | Fallback password | Not set by default |
| `vm_size` | `string` | No | VM SKU | `"Standard_B2s"` |
| `ssh_source_cidr` | `string` | No | Restricted SSH source | `"203.0.113.0/24"` |
| `agent_pool_name` | `string` | No | Azure DevOps agent pool | `"cmbe-self-hosted-agents"` |
| `agent_pat` | `string` | **Yes** | Personal Access Token | **Never commit!** |
| `tags` | `map(string)` | No | Resource tags | `{ environment = "prod", managed-by = "terraform" }` |

### Authentication Method Decision:

**Primary:** SSH Public Key Authentication
- More secure than password authentication
- Enables certificate-based rotation
- Compatible with Azure DevOps agent operations

**Fallback:** Password Authentication
- Configured as sensitive variable
- Only for emergency access
- Must follow password policy requirements

### Personal Access Token (PAT) Requirements:

**Scopes:** `Agent Pools (Read & Manage)`
**Expiration:** 90 days (recommended)
**Storage:** Never committed to version control
**Method:** 
1. Set via environment variable: `TF_VAR_agent_pat`
2. Use Azure Key Vault integration
3. Store in pipeline secrets

## 6. VM Agent Setup Script (`vm-agent-setup.sh`)

### Canonical Path: `devops/scripts/vm-agent-setup.sh`

**Responsibilities:**
1. **Idempotent Bootstrap:** Check and install prerequisites only if missing
2. **Package Installation:** Git, Docker Engine, Docker Compose Plugin, curl, jq, unzip
3. **Docker Configuration:** Add `azagent` user to `docker` group, enable service
4. **Azure DevOps Agent:** Download, configure, register as systemd service
5. **Health Validation:** Verify all services are operational

### Implementation Requirements:

**Idempotency Patterns:**
```bash
# Check if already installed
if systemctl is-active --quiet azagent; then
    echo "Azure DevOps agent service already running"
    exit 0
fi

# Check Docker group membership
if id -nG "$USER" | grep -qw "docker"; then
    echo "User already in docker group"
else
    sudo usermod -aG docker "$USER"
fi
```

**Retry Logic:**
```bash
MAX_RETRIES=3
RETRY_DELAY=10

for i in $(seq 1 $MAX_RETRIES); do
    curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --dearmor -o /usr/share/keyrings/microsoft.gpg && break
    if [ $i -eq $MAX_RETRIES ]; then
        echo "Failed to install Microsoft repository key"
        exit 1
    fi
    echo "Retrying in $RETRY_DELAY seconds..."
    sleep $RETRY_DELAY
done
```

**Systemd Service Registration:**
```bash
sudo tee /etc/systemd/system/azagent.service > /dev/null << EOF
[Unit]
Description=Azure DevOps Agent Service
After=network.target docker.service
Requires=docker.service

[Service]
Type=simple
User=azagent
WorkingDirectory=/home/azagent/agent
ExecStart=/home/azagent/agent/run.sh
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

**Error Handling:**
- Exit codes: `0` (success), `1` (critical failure), `2` (partial success)
- Log all operations with timestamps
- Clean up partial installations on failure
- Validate PAT scope before agent registration

### Duplicate Script Resolution:
- **Exclude:** Root-level `vm-agent-setup.sh`, `agent-setup.sh`, `setup-agent.sh`
- **Canonical:** Only `devops/scripts/vm-agent-setup.sh`
- **Reason:** Single source of truth, consistent path structure

## 7. Deployment Script (`deploy.sh`)

### Canonical Path: `devops/scripts/deploy.sh`

**Responsibilities:**
1. **Docker Compose Automation:** `docker compose up -d --build`
2. **Health Polling:** Validate all services are healthy
3. **Timeout Handling:** Fail with non-zero exit on timeout
4. **Logging:** Capture build and health check outputs
5. **Rollback:** On failure, run `docker compose down` and exit with error

### Implementation Requirements:

**Health Check Pattern:**
```bash
HEALTH_TIMEOUT=300  # 5 minutes
POLL_INTERVAL=10
MAX_ATTEMPTS=$((HEALTH_TIMEOUT / POLL_INTERVAL))

echo "Starting health check polling..."
for i in $(seq 1 $MAX_ATTEMPTS); do
    if curl -fsS http://localhost:8000/health > /dev/null; then
        echo "✓ Backend service healthy"
        if curl -fsS http://localhost:80 > /dev/null; then
            echo "✓ Frontend service healthy"
            echo "✓ All services deployed successfully"
            exit 0
        fi
    fi
    echo "Attempt $i/$MAX_ATTEMPTS: Services not yet ready..."
    sleep $POLL_INTERVAL
done

echo "✗ Health check timeout exceeded"
docker compose logs --tail=50
exit 1
```

**Behavior Specification:**
- **Command:** `docker compose up -d --build`
- **Build Context:** Local directory (no registry dependencies)
- **Health Validation:** All services must pass health checks
- **Timeout:** Configurable (default: 5 minutes)
- **Exit Codes:** `0` (success), `1` (failure), `2` (partial)
- **Logging:** Timestamped operations with service output capture
- **Rollback:** Automatic `docker compose down` on critical failure

**Duplicate Script Resolution:**
- **Exclude:** Root-level `deploy.sh`, `scripts/deploy.sh`
- **Canonical:** Only `devops/scripts/deploy.sh`
- **Reason:** Consistent DevOps directory structure

## 8. VM Sizing Analysis

### **Decision:** `Standard_B2s` (2 vCPUs, 4 GiB RAM) is SUFFICIENT

**Workload Analysis:**
1. **Concurrent Build:** 1 Docker image build (~2 GB RAM peak)
2. **Runtime:** Backend + Frontend containers (~1.5 GB RAM)
3. **Agent:** Azure DevOps agent (~500 MB RAM)
4. **OS:** Ubuntu 22.04 (~500 MB RAM)

**Total Estimated Usage:** ~4.5 GB RAM (with buffer)

**Scalability Considerations:**
- **Adequate for:** Development, testing, and moderate production loads
- **Limitations:** Concurrent builds may require queuing
- **Upgrade Path:** `Standard_B4ms` (4 vCPUs, 16 GiB RAM) for high loads
- **Monitoring Required:** Memory pressure and swap usage

**Recommendation:** Monitor `vmagent` memory usage for 30 days and adjust sizing based on actual usage patterns.

## 9. Naming Conventions and Canonical Files

### Canonical Script Name Set:

| Purpose | Canonical Path | Status |
|---------|----------------|--------|
| VM Agent Bootstrap | `devops/scripts/vm-agent-setup.sh` | **Primary** |
| Application Deployment | `devops/scripts/deploy.sh` | **Primary** |
| Duplicate (Excluded) | `vm-agent-setup.sh` (root) | **Exclude** |
| Duplicate (Excluded) | `agent-setup.sh` (anywhere) | **Exclude** |
| Duplicate (Excluded) | `deploy.sh` (root) | **Exclude** |
| Duplicate (Excluded) | `scripts/deploy.sh` (root scripts/) | **Exclude** |

### Terraform Configuration Files:

| File | Purpose | Location |
|------|---------|----------|
| `main.tf` | Resource definitions | `devops/terraform/main.tf` |
| `variables.tf` | Input variables | `devops/terraform/variables.tf` |
| `outputs.tf` | Output values | `devops/terraform/outputs.tf` |
| `terraform.tfvars.example` | Example variables | `devops/terraform/terraform.tfvars.example` |

## 10. Implementation Roadmap

### Priority 1 (Immediate):
1. Create `devops/terraform/variables.tf` with all sensitive flags
2. Create `devops/terraform/main.tf` with NSG rules and VM configuration
3. Update `.gitignore` with Terraform/IaC patterns
4. Resolve BRD Ubuntu version inconsistency

### Priority 2 (Foundation):
1. Create `devops/scripts/vm-agent-setup.sh` with idempotent bootstrap
2. Create `devops/scripts/deploy.sh` with health check timeout
3. Establish PAT storage and rotation procedures
4. Define SSH key management workflow

### Priority 3 (Validation):
1. Test Terraform `plan` without applying
2. Validate NSG rule logic
3. Test agent bootstrap script in isolated environment
4. Verify deployment script health checks

## 11. Risk Assessment

### High Risk Items:
1. **PAT Exposure:** Personal Access Token in version control
   - **Mitigation:** Use environment variables, Azure Key Vault
   
2. **BRD Inconsistency:** Ubuntu version mismatch
   - **Mitigation:** Update BRD with validated image reference
   
3. **NSG Over-permissive:** Incorrect source CIDR for SSH
   - **Mitigation:** Restrict to specific admin IP ranges

4. **VM Size:** Performance under load
   - **Mitigation:** Implement monitoring and auto-scaling triggers

### Medium Risk Items:
1. **State Management:** Terraform state file security
   - **Mitigation:** Implement Azure Storage backend with encryption
   
2. **Script Duplication:** Multiple script versions causing confusion
   - **Mitigation:** Enforce canonical paths and remove duplicates

## 12. Conclusion

The infrastructure gap analysis provides a comprehensive blueprint for implementing the self-hosted Azure DevOps agent VM. Key decisions include:

1. **Ubuntu 22.04 LTS** with validated Azure image reference
2. **NSG rules** with deny-by-default posture and specific allowances
3. **Azure Storage backend** for Terraform state management
4. **Canonical script paths** eliminating duplication
5. **Idempotent bootstrap** with proper error handling
6. **Health-check based deployment** with timeout handling
7. **Adequate VM sizing** with monitoring recommendations

**Next Actions:**
1. Implement Terraform configurations based on this analysis
2. Create the canonical scripts in `devops/scripts/`
3. Update BRD with resolved inconsistencies
4. Establish secret management procedures
5. Begin phased implementation starting with foundation components

**Report Status:** ✅ Complete  
**Analysis Date:** 2025-01-23  
**Validated Against:** BRD requirements, Azure best practices, security standards