# Contract Management System - DevOps Guide

## Overview
This document provides end-to-end instructions for provisioning, configuring, and operating the Contract Management System infrastructure and CI/CD pipeline. The system uses a combination of Azure infrastructure, self-hosted agents, Docker containerization, and Azure Pipelines for continuous integration and deployment.

## Important Constraints
- **No Registry**: Images are built locally and not pushed to any container registry
- **Self-Hosted Agents Only**: All pipeline execution requires self-hosted agents
- **In-Memory Storage**: Backend uses in-memory store; data is not persisted across restarts
- **Version Control Hygiene**: Never commit `terraform.tfstate`, `.terraform/` directories, or `terraform.tfvars` files to version control

## Prerequisites

### Azure Account Requirements
- **Azure Subscription**: An active Azure subscription with sufficient permissions to create resources
- **Azure DevOps Organization**: An existing Azure DevOps org
- **Azure DevOps Project**: Create or use an existing project within your Azure DevOps org

### Agent Pool Configuration
- **Azure DevOps Agent Pool**: Create a self-hosted agent pool named `agent_cmbe_name`
- **Personal Access Token (PAT)**: Generate a PAT with **Agent Pools (Read & Manage)** scope
- **Repo Access**: Ensure the PAT has access to the GitHub repository

### Local Development Tools
- **Docker** and **Docker Compose**: For local container orchestration
- **Terraform CLI** (v1.5.0+): For infrastructure provisioning
- **Git CLI**: For source control
- **Azure CLI** (optional): For Azure resource management

## Infrastructure Provisioning with Terraform

### Step 1: Configure Terraform Variables
1. Navigate to the terraform directory:
   ```bash
   cd devops/terraform
   ```

2. Copy the example variables file and update with your actual values:
   ```bash
   cp terraform.tfvars.example terraform.tfvars
   ```

3. Edit `terraform.tfvars` with your actual values:
   ```hcl
   subscription_id = "your-azure-subscription-id"
   location = "centralindia"  # Or your preferred region
   resource_group_name = "contract-mgmt-rg"
   admin_username = "azureuser"
   vm_size = "Standard_B2s"
   ```

### Step 2: Initialize and Apply Terraform
1. Initialize Terraform with Azure provider:
   ```bash
   terraform init
   ```

2. Review the execution plan:
   ```bash
   terraform plan
   ```

3. Apply the infrastructure:
   ```bash
   terraform apply
   ```

**⚠️ Important**: Never commit `terraform.tfstate`, `.terraform/` directories, or `terraform.tfvars` files to version control. These should be kept out of Git using `.gitignore` or stored in a remote backend.

### Step 3: Capture Output Values
After successful apply, note the following outputs:
```bash
terraform output
```

Key outputs to capture:
- **vm_public_ip**: Public IP address for SSH access
- **vm_name**: Name of the Azure VM
- **resource_group_name**: Azure resource group name
- **ssh_connect_command**: Pre-formatted SSH command
- **application_url**: Frontend application URL (port 5173)
- **backend_health_url**: Backend health check URL (port 8000)

## Setting Up Self-Hosted Azure DevOps Agent

### Step 1: SSH to Provisioned VM
Use the SSH command from Terraform outputs:
```bash
ssh azureuser@<vm_public_ip>
```

### Step 2: Run Agent Setup Script
1. Transfer the setup script to the VM (or clone the repo):
   ```bash
   git clone <repository-url>
   cd contract-management-system
   ```

2. Run the agent bootstrap script:
   ```bash
   sudo bash devops/scripts/vm-agent-setup.sh
   ```

### Step 3: Configure Agent Registration
During setup, you'll need to provide:
- **AZP_URL**: Your Azure DevOps organization URL (e.g., `https://dev.azure.com/your-org`)
- **AZP_TOKEN**: Your PAT with Agent Pools (Read & Manage) scope
- **AZP_POOL**: Agent pool name (`agent_cmbe_name`)
- **AZP_AGENT_NAME**: Name for this agent (e.g., `cm-vm-agent-01`)

### Step 4: Verify Agent Status
1. In Azure DevOps portal, navigate to: **Project Settings** → **Agent Pools**
2. Check that your agent appears in the `agent_cmbe_name` pool
3. Ensure agent status is **Idle** (ready for jobs)

## Configuring Azure Pipelines

### Step 1: Import Pipeline Configuration
1. In your Azure DevOps project, navigate to **Pipelines** → **Create Pipeline**
2. Select your repository source (GitHub)
3. Choose **Existing Azure Pipelines YAML file**
4. Select path: `devops/azure-pipelines.yml`
5. Save and run the pipeline

### Step 2: Configure Variable Group
Create a variable group named `contract-management-ci-secrets` with:

**Required Secrets:**
```yaml
NVD_API_KEY: "your-nvd-api-key"  # For OWASP Dependency-Check
AZP_TOKEN: "your-azure-devops-pat"  # For self-hosted agent scenarios (optional)
```

**Optional Environment Variables (can be set in pipeline variables):**
```yaml
APP_NAME: "Contract Management System"
APP_VERSION: "1.0.0"
CORS_ORIGINS: "http://localhost:5173,http://localhost:5174"
IMAGE_TAG: "latest"
VITE_API_BASE_URL: "http://backend:8000"
VITE_APP_TITLE: "Contract Management System"
NODE_ENV: "production"
LOG_LEVEL: "INFO"
```

**⚠️ Note**: Images are built locally with no registry push. The `IMAGE_TAG` is used for local Docker tagging only.

### Step 3: Configure Pipeline Triggers
By default, the pipeline triggers on:
- **Branch**: Main branch commits
- **PR Validation**: Pull requests to main branch
- **Manual**: Can be triggered manually for any branch

### Step 4: Enable Security Scanning
Ensure OWASP Dependency-Check is configured with:
1. Valid NVD API key in variable group
2. Internet access from pipeline agent (for vulnerability database updates)
3. Sufficient timeout (45 minutes configured)

## End-to-End Pipeline Run Sequence

The complete flow from infrastructure to successful pipeline run:

1. **Terraform Setup** (`terraform apply`) → Provisions Azure VM and network resources
2. **VM Configuration** (SSH + `vm-agent-setup.sh`) → Installs Docker, configures agent
3. **Pipeline Configuration** (Import YAML + variable group) → Sets up CI/CD workflow
4. **Pipeline Execution** → Builds, tests, scans, and deploys application
5. **Validation** → Health checks ensure application is running

## Local Development with Docker Compose

### Quick Start
1. Navigate to project root:
   ```bash
   cd /path/to/contract-management-system
   ```

2. Start all services:
   ```bash
   docker compose -f devops/docker-compose.yml up -d
   ```

3. Access applications:
   - **Frontend**: http://localhost:5173
   - **Backend API**: http://localhost:8000
   - **Backend Health**: http://localhost:8000/health

### Port Mapping
- **Backend**: 8000 (container) → 8000 (host)
- **Frontend**: 80 (container) → 5173 (host)

### Environment Variables for Local Development
Set variables in `.env` file or export them:
```bash
export APP_NAME="Contract Management System (Local)"
export APP_VERSION="1.0.0-local"
export CORS_ORIGINS="http://localhost:5173,http://localhost:5174"
export IMAGE_TAG="local"
export VITE_API_BASE_URL="http://localhost:8000"
```

### Using the Deploy Script
For automated deployment (used in CI/CD):
```bash
bash devops/scripts/deploy.sh
```

## CI/CD Pipeline Stages

### 1. Build Stage
- **Purpose**: Compile and validate application code
- **Tasks**:
  - Checkout source code
  - Set up Python environment (3.11)
  - Install dependencies
  - Run Python tests with pytest
  - Build frontend assets (npm)
  - Validate Docker image builds

### 2. Security Scan Stage
- **Purpose**: Perform security vulnerability analysis
- **Tasks**:
  - **Semgrep SAST**: Static Application Security Testing
  - **OWASP Dependency-Check**: Software Composition Analysis
    - Backend: Scan `requirements.txt`
    - Frontend: Scan `package-lock.json`
  - **CVSS Threshold**: Fail on vulnerabilities ≥7.0
  - **Reports**: HTML artifacts published

### 3. Deploy Stage
- **Purpose**: Deploy application to local environment
- **Trigger**: Only on main branch (production deployment)
- **Tasks**:
  - Execute `deploy.sh` script
  - Validate application health
  - Health check retry on failure

## Troubleshooting

### Agent Registration Issues
**Problem**: Agent fails to register with Azure DevOps
**Solution**:
1. Verify PAT has correct scopes (Agent Pools: Read & Manage)
2. Check AZP_URL format: `https://dev.azure.com/your-org`
3. Ensure network connectivity from VM to Azure DevOps
4. Check agent logs: `~/azagent/_diag/Agent_*.log`

### Docker Permission Errors
**Problem**: Docker commands fail with permission denied
**Solution**:
1. Add user to docker group: `sudo usermod -aG docker $USER`
2. Log out and log back in for group changes to take effect
3. Verify: `docker ps` should work without sudo

### Pipeline Failures
**Problem**: Pipeline jobs stuck or failing
**Solution**:
1. Check agent status in Azure DevOps pool
2. Verify agent has sufficient resources (CPU, memory)
3. Check pipeline logs for specific error messages
4. Ensure all required environment variables are set

### Scan Failures
**Problem**: OWASP Dependency-Check fails
**Solution**:
1. Verify NVD_API_KEY is correctly set in variable group
2. Check network connectivity for NVD database updates
3. Increase timeout if needed (default: 45 minutes)
4. Run locally to debug: `dependency-check --scan requirements.txt`

### Health Check Failures
**Problem**: Application health check fails during deployment
**Solution**:
1. Check if services are running: `docker ps`
2. Verify port mappings are correct
3. Check service logs: `docker logs <container-name>`
4. Ensure all environment variables are correctly configured

## Version Control Hygiene

**CRITICAL**: The following files and directories must NEVER be committed to version control:

```bash
# Terraform state and configuration
terraform.tfstate
terraform.tfstate.backup
*.tfstate.*
.terraform/
terraform.tfvars

# Local credentials and secrets
*.env.local
*.pem
*.key
*.secret
```

**Recommended .gitignore additions:**
```gitignore
# Terraform
terraform.tfstate
terraform.tfstate.backup
*.tfstate.*
.terraform/
terraform.tfvars

# Environment files (except examples)
.env
.env.local
```

**Protection Strategy**:
- Use `.git/info/exclude` for repository-specific ignores
- Store real `terraform.tfvars` in secure location outside repo
- Consider using Azure Key Vault for sensitive values

## Agent Maintenance
- **Regular Updates**: Keep agent VM OS and Docker updated
- **Monitoring**: Monitor agent health and job execution times
- **Scaling**: Add more agents to pool for parallel job execution

## Pipeline Maintenance
- **Schedule**: Run regular scheduled builds
- **Certificate Updates**: Update SSL certificates as needed
- **Dependency Updates**: Keep base images and dependencies updated
- **Backup**: Backup pipeline configuration and variable groups

## Architecture Notes

### Container Architecture
- **Backend**: FastAPI Python application with in-memory data store
- **Frontend**: React/Vite application served by nginx
- **Proxy Configuration**: Frontend nginx proxies `/api` requests to backend
- **No Persistence**: Backend data is ephemeral (in-memory only)

### Network Architecture
- **Bridge Network**: `cm_net` for inter-container communication
- **Port Mapping**: Frontend (80→5173), Backend (8000→8000)
- **Localhost Access**: Services accessible via localhost on mapped ports

### Security Architecture
- **No Registry**: Images never leave local environment
- **Self-Hosted Only**: No external CI/CD services used
- **Secret Management**: Variables stored in Azure DevOps variable groups
- **Scanning**: OWASP Dependency-Check and Semgrep SAST integrated

## Contributing to DevOps Configuration

### Adding New Services
1. Create Dockerfile in `devops/` directory
2. Update `docker-compose.yml` with service definition
3. Add build validation in `azure-pipelines.yml`
4. Update `deploy.sh` script for deployment
5. Document in README

### Modifying Pipeline Stages
1. Edit `azure-pipelines.yml` with new stages/jobs
2. Update agent requirements if needed
3. Test locally with Azure Pipelines CLI
4. Update README documentation

### Adding Infrastructure Components
1. Add Terraform resources in `devops/terraform/main.tf`
2. Update variables in `variables.tf`
3. Add outputs in `outputs.tf`
4. Update example values in `terraform.tfvars.example`
5. Test with `terraform plan`
6. Update README

## Support and Contact
For issues with DevOps configuration:
1. Check troubleshooting section
2. Review pipeline logs
3. Verify agent status
4. Consult repository maintainers

## Changelog
- **v1.0**: Initial DevOps guide with Terraform, Azure Pipelines, Docker Compose