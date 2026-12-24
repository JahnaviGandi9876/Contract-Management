#!/usr/bin/env bash
set -euo pipefail

# vm-agent-setup.sh - Idempotent bootstrap script for self-hosted Azure DevOps agent VM
# This script provisions an Ubuntu 24.04 VM with Docker, Node.js, Python, Java,
# and configures an Azure DevOps agent for CI/CD pipeline execution.
# Run with: sudo bash vm-agent-setup.sh

# Script metadata
readonly SCRIPT_NAME
SCRIPT_NAME="$(basename "$0")"
readonly SCRIPT_DIR
SCRIPT_DIR="$(dirname "$0")"

# Color codes for output
readonly COLOR_RED='\033[0;31m'
readonly COLOR_GREEN='\033[0;32m'
readonly COLOR_YELLOW='\033[1;33m'
readonly COLOR_RESET='\033[0m'

# Required environment variables
readonly REQUIRED_ENV_VARS=(
    "AZP_URL"
    "AZP_TOKEN"
)

# Configuration defaults
readonly DEFAULT_AZP_AGENT_VERSION="3.243.0"
readonly DEFAULT_AZP_POOL="agent_cmbe_name"
readonly AGENT_INSTALL_DIR="/opt/azagent"
readonly AGENT_USER="azagent"
readonly AGENT_GROUP="azagent"

# Logging helper
log_message() {
    local level="$1"
    local message="$2"
    local timestamp
    timestamp="$(date '+%Y-%m-%d %H:%M:%S')"
    
    case "$level" in
        "ERROR")
            echo -e "${COLOR_RED}[ERROR]${COLOR_RESET} $timestamp $message" >&2
            ;;
        "WARN")
            echo -e "${COLOR_YELLOW}[WARN]${COLOR_RESET} $timestamp $message"
            ;;
        "INFO")
            echo "[INFO] $timestamp $message"
            ;;
        "STEP")
            echo -e "${COLOR_GREEN}[STEP]${COLOR_RESET} $timestamp $message"
            ;;
        *)
            echo "[$level] $timestamp $message"
            ;;
    esac
}

# Retry helper with exponential backoff
retry_with_backoff() {
    local max_retries="$1"
    local retry_delay="$2"
    local command="$3"
    local attempt=1
    local result=0
    
    while [[ $attempt -le $max_retries ]]; do
        log_message "INFO" "Attempt $attempt/$max_retries: $command"
        
        if eval "$command"; then
            log_message "INFO" "Command succeeded on attempt $attempt"
            return 0
        else
            result=$?
            log_message "WARN" "Command failed on attempt $attempt with exit code $result"
            
            if [[ $attempt -eq $max_retries ]]; then
                log_message "ERROR" "Max retries ($max_retries) reached for command: $command"
                return $result
            fi
            
            local delay="$((retry_delay * (2 ** (attempt - 1))))"
            log_message "INFO" "Retrying in $delay seconds..."
            sleep "$delay"
        fi
        
        ((attempt++))
    done
    
    return 1
}

# Idempotency helpers
is_step_completed() {
    local step_id="$1"
    [[ -f "/tmp/vm-setup-$step_id.completed" ]]
}

mark_step_completed() {
    local step_id="$1"
    touch "/tmp/vm-setup-$step_id.completed"
    log_message "INFO" "Step $step_id marked as completed"
}

# Update package lists and install basic utilities
install_basic_packages() {
    if is_step_completed "basic_packages"; then
        log_message "INFO" "Basic packages already installed, skipping"
        return 0
    fi
    
    log_message "STEP" "Updating package lists and installing basic utilities"
    
    retry_with_backoff 5 10 "apt-get update -y"
    
    # Install essential packages
    local packages=(
        ca-certificates curl jq unzip
        git python3 python3-venv python3-pip
        default-jre-headless  # For OWASP Dependency-Check
        apt-transport-https
        software-properties-common
        gnupg lsb-release
    )
    
    retry_with_backoff 3 5 "apt-get install -y ${packages[*]}"
    
    mark_step_completed "basic_packages"
    log_message "INFO" "Basic packages installed successfully"
}

# Install Docker Engine and docker-compose-plugin from Docker's official repository
install_docker() {
    if is_step_completed "docker_install"; then
        log_message "INFO" "Docker already installed, skipping"
        return 0
    fi
    
    log_message "STEP" "Installing Docker Engine and docker-compose-plugin"
    
    # Add Docker's official GPG key
    install -m 0755 -d /etc/apt/keyrings
    retry_with_backoff 3 5 "curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc"
    chmod a+r /etc/apt/keyrings/docker.asc
    
    # Add Docker repository
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" > /etc/apt/sources.list.d/docker.list
    
    # Update package lists
    retry_with_backoff 5 10 "apt-get update -y"
    
    # Install Docker packages
    local docker_packages=(
        docker-ce docker-ce-cli containerd.io
        docker-buildx-plugin docker-compose-plugin
    )
    
    retry_with_backoff 3 5 "apt-get install -y ${docker_packages[*]}"
    
    # Enable and start Docker service
    systemctl enable docker.service
    systemctl start docker.service
    
    # Verify Docker installation
    if docker --version && docker compose version; then
        mark_step_completed "docker_install"
        log_message "INFO" "Docker installed successfully"
    else
        log_message "ERROR" "Docker installation verification failed"
        exit 1
    fi
}

# Install Node.js 20 using NodeSource repository
install_nodejs() {
    if is_step_completed "nodejs_install"; then
        log_message "INFO" "Node.js already installed, skipping"
        return 0
    fi
    
    log_message "STEP" "Installing Node.js 20"
    
    # Add NodeSource repository
    retry_with_backoff 3 5 "curl -fsSL https://deb.nodesource.com/setup_20.x | bash -"
    
    # Install Node.js
    retry_with_backoff 3 5 "apt-get install -y nodejs"
    
    # Verify installation
    if node --version && npm --version; then
        mark_step_completed "nodejs_install"
        log_message "INFO" "Node.js 20 installed successfully"
    else
        log_message "ERROR" "Node.js installation verification failed"
        exit 1
    fi
}

# Create dedicated non-root agent user and add to docker group
create_agent_user() {
    if is_step_completed "agent_user"; then
        log_message "INFO" "Agent user already configured, skipping"
        return 0
    fi
    
    log_message "STEP" "Creating dedicated agent user"
    
    # Create user if doesn't exist
    if ! id "$AGENT_USER" &>/dev/null; then
        useradd -m -s /bin/bash "$AGENT_USER"
        log_message "INFO" "Created user: $AGENT_USER"
    else
        log_message "INFO" "User $AGENT_USER already exists"
    fi
    
    # Add user to docker group
    if ! groups "$AGENT_USER" | grep -q '\bdocker\b'; then
        usermod -aG docker "$AGENT_USER"
        log_message "INFO" "Added $AGENT_USER to docker group"
    else
        log_message "INFO" "$AGENT_USER already in docker group"
    fi
    
    mark_step_completed "agent_user"
    log_message "INFO" "Agent user configuration completed"
}

# Download and configure Azure DevOps agent
install_azure_devops_agent() {
    if is_step_completed "azdevops_agent"; then
        log_message "INFO" "Azure DevOps agent already installed, skipping"
        return 0
    fi
    
    log_message "STEP" "Installing Azure DevOps agent"
    
    # Validate required environment variables
    for var in "${REQUIRED_ENV_VARS[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            log_message "ERROR" "Required environment variable $var is not set"
            log_message "ERROR" "Please set: export $var=<value> before running this script"
            log_message "ERROR" "For AZP_URL: Your Azure DevOps organization URL (e.g., https://dev.azure.com/your-org)"
            log_message "ERROR" "For AZP_TOKEN: Your PAT with Agent Pools (Read & Manage) scope"
            exit 1
        fi
    done
    
    # Set default values for optional variables
    local azp_agent_version="${AZP_AGENT_VERSION:-$DEFAULT_AZP_AGENT_VERSION}"
    local azp_pool="${AZP_POOL:-$DEFAULT_AZP_POOL}"
    local azp_agent_name="${AZP_AGENT_NAME:-$(hostname)}"
    
    # Create agent installation directory
    mkdir -p "$AGENT_INSTALL_DIR"
    chown -R "$AGENT_USER:$AGENT_GROUP" "$AGENT_INSTALL_DIR"
    
    # Download agent
    local agent_url="https://vstsagentpackage.azureedge.net/agent/$azp_agent_version/vsts-agent-linux-x64-$azp_agent_version.tar.gz"
    local agent_tar="$AGENT_INSTALL_DIR/agent.tar.gz"
    
    log_message "INFO" "Downloading Azure DevOps agent version $azp_agent_version"
    retry_with_backoff 3 5 "curl -fSL -o '$agent_tar' '$agent_url'"
    
    # Extract agent
    log_message "INFO" "Extracting agent archive"
    tar -xz -C "$AGENT_INSTALL_DIR" -f "$agent_tar"
    rm -f "$agent_tar"
    
    # Fix permissions
    chown -R "$AGENT_USER:$AGENT_GROUP" "$AGENT_INSTALL_DIR"
    
    # Configure agent
    log_message "INFO" "Configuring Azure DevOps agent"
    
    # Switch to agent user context and configure
    su - "$AGENT_USER" -c "
        cd '$AGENT_INSTALL_DIR'
        ./config.sh --unattended \
            --url '$AZP_URL' \
            --auth pat \
            --token '$AZP_TOKEN' \
            --pool '$azp_pool' \
            --agent '$azp_agent_name' \
            --acceptTeeEula \
            --replace \
            --work '_work'
    "
    
    if [[ $? -eq 0 ]]; then
        log_message "INFO" "Agent configuration successful"
    else
        log_message "ERROR" "Agent configuration failed"
        exit 1
    fi
    
    # Install systemd service
    log_message "INFO" "Installing agent as systemd service"
    cd "$AGENT_INSTALL_DIR"
    ./svc.sh install "$AGENT_USER"
    ./svc.sh start
    
    mark_step_completed "azdevops_agent"
    log_message "INFO" "Azure DevOps agent installation completed"
}

# Verification and summary
verify_installation() {
    log_message "STEP" "Verifying installation"
    
    log_message "INFO" "Verification Summary:"
    log_message "INFO" "====================="
    
    # Check Docker
    if command -v docker &>/dev/null; then
        log_message "INFO" "✓ Docker: $(docker --version | head -1)"
    else
        log_message "ERROR" "✗ Docker: Not found"
    fi
    
    # Check Docker Compose
    if command -v docker-compose &>/dev/null || docker compose version &>/dev/null; then
        if command -v docker-compose &>/dev/null; then
            log_message "INFO" "✓ Docker Compose: $(docker-compose --version)"
        else
            log_message "INFO" "✓ Docker Compose Plugin: $(docker compose version)"
        fi
    else
        log_message "ERROR" "✗ Docker Compose: Not found"
    fi
    
    # Check Node.js
    if command -v node &>/dev/null; then
        log_message "INFO" "✓ Node.js: $(node --version)"
    else
        log_message "ERROR" "✗ Node.js: Not found"
    fi
    
    # Check Java
    if command -v java &>/dev/null; then
        log_message "INFO" "✓ Java: $(java -version 2>&1 | head -1)"
    else
        log_message "ERROR" "✗ Java: Not found"
    fi
    
    # Check Git
    if command -v git &>/dev/null; then
        log_message "INFO" "✓ Git: $(git --version)"
    else
        log_message "ERROR" "✗ Git: Not found"
    fi
    
    # Check Python
    if command -v python3 &>/dev/null; then
        log_message "INFO" "✓ Python: $(python3 --version)"
    else
        log_message "ERROR" "✗ Python: Not found"
    fi
    
    # Check agent service
    if systemctl is-active --quiet azagent.service; then
        log_message "INFO" "✓ Azure DevOps Agent Service: Active"
    else
        log_message "WARN" "⚠ Azure DevOps Agent Service: Not active"
    fi
    
    log_message "INFO" "====================="
}

# Main execution flow
main() {
    log_message "STEP" "Starting VM bootstrap for self-hosted Azure DevOps agent"
    log_message "INFO" "Script: $SCRIPT_NAME"
    log_message "INFO" "Running on: $(uname -a)"
    
    # Check if running with sudo/root
    if [[ $EUID -ne 0 ]]; then
        log_message "ERROR" "This script must be run as root. Use: sudo bash $0"
        exit 1
    fi
    
    # Validate OS
    if [[ ! -f /etc/os-release ]]; then
        log_message "ERROR" "Cannot determine OS distribution"
        exit 1
    fi
    
    source /etc/os-release
    if [[ "$ID" != "ubuntu" ]] || [[ "$VERSION_ID" != "24.04" ]]; then
        log_message "WARN" "This script is designed for Ubuntu 24.04. Running on: $ID $VERSION_ID"
    fi
    
    # Execute installation steps
    install_basic_packages
    install_docker
    install_nodejs
    create_agent_user
    install_azure_devops_agent
    verify_installation
    
    log_message "STEP" "VM bootstrap completed successfully"
    log_message "INFO" ""
    log_message "INFO" "Next steps:"
    log_message "INFO" "1. Verify agent appears in Azure DevOps portal under pool: ${AZP_POOL:-$DEFAULT_AZP_POOL}"
    log_message "INFO" "2. Configure pipeline using devops/azure-pipelines.yml"
    log_message "INFO" "3. Run pipeline using self-hosted agents"
    log_message "INFO" ""
    log_message "INFO" "Agent installation directory: $AGENT_INSTALL_DIR"
    log_message "INFO" "Agent user: $AGENT_USER"
    log_message "INFO" "Docker group membership configured for $AGENT_USER"
}

# Execute main function
main "$@"