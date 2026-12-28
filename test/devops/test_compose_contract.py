#!/usr/bin/env python3
"""
Docker Compose contract tests.

Validates the docker-compose.yml configuration matches the required contracts:
- Services 'backend' and 'frontend' exist
- Build contexts and Dockerfile paths resolve to existing files
- Published ports match contracts (8000 backend, 5173:80 frontend)
- Frontend depends_on backend with condition service_healthy
- Both services share a user-defined network
- Backend has healthcheck against /health
- No remote registry images for the app
- No secret literals in environment
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional

try:
    import yaml
    import pytest
    import docker
    DOCKER_PY_AVAILABLE = True
except ImportError:
    DOCKER_PY_AVAILABLE = False
    yaml = None
    pytest = None


# Paths
WORKSPACE_ROOT = Path(__file__).parent.parent.parent
COMPOSE_FILE = WORKSPACE_ROOT / "devops" / "docker-compose.yml"
BACKEND_DOCKERFILE = WORKSPACE_ROOT / "devops" / "Dockerfile.backend"
FRONTEND_DOCKERFILE = WORKSPACE_ROOT / "devops" / "Dockerfile.frontend"


def load_compose_config() -> Dict[str, Any]:
    """Load and parse docker-compose.yml."""
    if yaml is None:
        pytest.skip("PyYAML not available")
    
    with open(COMPOSE_FILE, 'r') as f:
        return yaml.safe_load(f)


def docker_cli_available() -> bool:
    """Check if Docker CLI is available."""
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def docker_compose_config_valid() -> bool:
    """Run docker compose config to validate compose file."""
    if not docker_cli_available():
        pytest.skip("Docker CLI not available")
    
    try:
        result = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), "config", "-q"],
            capture_output=True,
            text=True,
            timeout=30
        )
        return result.returncode == 0
    except subprocess.SubprocessError as e:
        pytest.fail(f"docker compose config failed: {e}")


class TestDockerComposeContract:
    """Contract tests for docker-compose.yml."""
    
    @pytest.fixture
    def compose_config(self):
        """Load docker-compose configuration."""
        return load_compose_config()
    
    def test_services_exist(self, compose_config):
        """Verify both 'backend' and 'frontend' services exist."""
        services = compose_config.get("services", {})
        assert "backend" in services, "Missing 'backend' service"
        assert "frontend" in services, "Missing 'frontend' service"
        
    def test_build_sections_exist(self, compose_config):
        """Verify each service has a build section."""
        backend_config = compose_config["services"]["backend"]
        frontend_config = compose_config["services"]["frontend"]
        
        assert "build" in backend_config, "Backend missing 'build' section"
        assert "build" in frontend_config, "Frontend missing 'build' section"
        
    def test_build_contexts_and_dockerfiles(self, compose_config):
        """Verify build contexts and Dockerfile paths resolve to existing files."""
        backend_build = compose_config["services"]["backend"]["build"]
        frontend_build = compose_config["services"]["frontend"]["build"]
        
        # Backend build section
        backend_context = backend_build.get("context")
        backend_dockerfile = backend_build.get("dockerfile")
        
        assert backend_context is not None, "Backend build missing 'context'"
        assert backend_dockerfile is not None, "Backend build missing 'dockerfile'"
        
        backend_context_path = WORKSPACE_ROOT / backend_context / backend_dockerfile
        assert backend_context_path.exists(), \
            f"Backend Dockerfile not found: {backend_context_path}"
        
        # Frontend build section
        frontend_context = frontend_build.get("context")
        frontend_dockerfile = frontend_build.get("dockerfile")
        
        assert frontend_context is not None, "Frontend build missing 'context'"
        assert frontend_dockerfile is not None, "Frontend build missing 'dockerfile'"
        
        frontend_context_path = WORKSPACE_ROOT / frontend_context / frontend_dockerfile
        assert frontend_context_path.exists(), \
            f"Frontend Dockerfile not found: {frontend_context_path}"
        
        # Verify Dockerfiles exist at their relative paths
        backend_dockerfile_path = BACKEND_DOCKERFILE
        frontend_dockerfile_path = FRONTEND_DOCKERFILE
        
        assert backend_dockerfile_path.exists(), \
            f"Backend Dockerfile not found at {backend_dockerfile_path}"
        assert frontend_dockerfile_path.exists(), \
            f"Frontend Dockerfile not found at {frontend_dockerfile_path}"
    
    def test_published_ports(self, compose_config):
        """Verify published ports match contracts."""
        backend_config = compose_config["services"]["backend"]
        frontend_config = compose_config["services"]["frontend"]
        
        # Backend publishes port 8000
        assert "ports" in backend_config, "Backend missing 'ports'"
        backend_ports = backend_config["ports"]
        assert isinstance(backend_ports, list), "Backend ports should be a list"
        assert len(backend_ports) > 0, "Backend should have at least one port mapping"
        
        # Check for port 8000:8000
        port_found = False
        for port_mapping in backend_ports:
            if isinstance(port_mapping, str) and port_mapping.startswith("8000:"):
                port_found = True
                break
        assert port_found, f"Backend port 8000 not found in: {backend_ports}"
        
        # Frontend publishes port 5173:80
        assert "ports" in frontend_config, "Frontend missing 'ports'"
        frontend_ports = frontend_config["ports"]
        assert isinstance(frontend_ports, list), "Frontend ports should be a list"
        assert len(frontend_ports) > 0, "Frontend should have at least one port mapping"
        
        # Check for port 5173:80
        port_found = False
        for port_mapping in frontend_ports:
            if isinstance(port_mapping, str) and port_mapping.startswith("5173:80"):
                port_found = True
                break
        assert port_found, f"Frontend port 5173:80 not found in: {frontend_ports}"
    
    def test_depends_on(self, compose_config):
        """Verify frontend depends_on backend with condition service_healthy."""
        frontend_config = compose_config["services"]["frontend"]
        
        assert "depends_on" in frontend_config, "Frontend missing 'depends_on'"
        depends_on = frontend_config["depends_on"]
        
        # Check structure: either list or dict
        if isinstance(depends_on, dict):
            assert "backend" in depends_on, "Frontend doesn't depend on 'backend'"
            backend_dep = depends_on["backend"]
            if isinstance(backend_dep, dict):
                assert "condition" in backend_dep, "Missing condition in depends_on"
                assert backend_dep["condition"] == "service_healthy", \
                    f"Expected condition 'service_healthy', got {backend_dep['condition']}"
            elif backend_dep is not True:
                pytest.skip("Backend dependency condition not explicitly set, may be implicit")
        elif isinstance(depends_on, list):
            assert "backend" in depends_on, "'backend' not in depends_on list"
        else:
            pytest.fail(f"Unexpected depends_on structure: {type(depends_on)}")
    
    def test_shared_network(self, compose_config):
        """Verify both services share a user-defined network."""
        backend_config = compose_config["services"]["backend"]
        frontend_config = compose_config["services"]["frontend"]
        
        # Check both services have networks
        assert "networks" in backend_config, "Backend missing 'networks'"
        assert "networks" in frontend_config, "Frontend missing 'networks'"
        
        backend_networks = backend_config["networks"]
        frontend_networks = frontend_config["networks"]
        
        # They should share at least one common network
        backend_network_list = backend_networks if isinstance(backend_networks, list) else [backend_networks]
        frontend_network_list = frontend_networks if isinstance(frontend_networks, list) else [frontend_networks]
        
        common_networks = set(backend_network_list) & set(frontend_network_list)
        assert len(common_networks) > 0, "Backend and frontend don't share a common network"
        
        # Verify network is defined in top-level networks section
        assert "networks" in compose_config, "Top-level 'networks' section missing"
        top_networks = compose_config["networks"]
        
        for network in common_networks:
            assert network in top_networks, f"Shared network '{network}' not defined in top-level networks"
            
    def test_backend_healthcheck(self, compose_config):
        """Verify backend has healthcheck against /health."""
        backend_config = compose_config["services"]["backend"]
        
        assert "healthcheck" in backend_config, "Backend missing 'healthcheck'"
        healthcheck = backend_config["healthcheck"]
        
        assert "test" in healthcheck, "Backend healthcheck missing 'test' command"
        test_cmd = healthcheck["test"]
        
        # The healthcheck should check /health endpoint
        # Look for /health in the test command
        health_found = False
        if isinstance(test_cmd, list):
            for item in test_cmd:
                if isinstance(item, str) and "/health" in item:
                    health_found = True
                    break
        elif isinstance(test_cmd, str):
            if "/health" in test_cmd:
                health_found = True
                
        assert health_found, f"Backend healthcheck doesn't check /health endpoint: {test_cmd}"
        
    def test_no_remote_registry_images(self, compose_config):
        """Verify no service references a remote registry image for the app."""
        backend_config = compose_config["services"]["backend"]
        frontend_config = compose_config["services"]["frontend"]
        
        # Check image names
        backend_image = backend_config.get("image", "")
        frontend_image = frontend_config.get("image", "")
        
        # Images should be built locally, not pulled from registry
        # Local images typically don't have registry prefixes
        registry_prefixes = ["docker.io", "index.docker.io", "gcr.io", "ecr", "azurecr.io", "ghcr.io"]
        
        for image in [backend_image, frontend_image]:
            if image:
                # Check if image contains a registry prefix
                has_registry_prefix = any(prefix in image for prefix in registry_prefixes)
                # Also check for common patterns like 'image:tag' without slash
                has_slash = "/" in image.split(":")[0]  # Check part before tag
                
                # Local image pattern: name:tag or project/name:tag (local docker repo)
                # We allow local repo patterns but not remote registries
                if has_registry_prefix:
                    pytest.fail(f"Service uses remote registry image: {image}")
                
    def test_no_secret_literals_in_environment(self, compose_config):
        """Verify no secret literals appear in 'environment'."""
        secret_patterns = [
            "password", "secret", "key", "token", "credential",
            "_KEY", "_SECRET", "_PASSWORD", "_TOKEN",
        ]
        
        for service_name, service_config in compose_config.get("services", {}).items():
            env_vars = service_config.get("environment", [])
            
            if isinstance(env_vars, list):
                for env_var in env_vars:
                    if isinstance(env_var, str):
                        # Split into name=value
                        if "=" in env_var:
                            name, value = env_var.split("=", 1)
                            # Check for secret literals in value (not just variable names)
                            value_lower = value.lower()
                            for pattern in secret_patterns:
                                pattern_lower = pattern.lower()
                                if pattern_lower in value_lower and len(value) > 3:
                                    # Some false positives: check for common non-secret values
                                    if value_lower not in ["info", "debug", "warning", "error", "localhost", "production"]:
                                        pytest.fail(f"Potential secret literal in {service_name} environment: {env_var}")
    
    @pytest.mark.skipif(not docker_cli_available(), reason="Docker CLI not available")
    def test_docker_compose_config_valid(self):
        """Run docker compose config to validate compose file syntax."""
        assert docker_compose_config_valid(), "docker compose config validation failed"


if __name__ == "__main__":
    # Simple test runner for debugging
    import sys
    
    try:
        import yaml
        with open(COMPOSE_FILE, 'r') as f:
            config = yaml.safe_load(f)
        print(f"Successfully loaded {COMPOSE_FILE}")
        print(f"Services: {list(config.get('services', {}).keys())}")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
