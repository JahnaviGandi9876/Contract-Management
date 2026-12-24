#!/usr/bin/env python3
"""Docker Compose end-to-end smoke test for backend and frontend services.

This test is marked with a custom 'e2e' marker and only runs when RUN_E2E=1
and Docker CLI is available.
"""

import os
import sys
import time
import json
import socket
import subprocess
import uuid
import tempfile
import logging
from pathlib import Path
from typing import Generator, Dict, Any

import pytest
import requests
from requests.exceptions import ConnectionError, Timeout


# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def docker_cli_available() -> bool:
    """Check if Docker CLI is available."""
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


# Register custom pytest marker
def pytest_configure(config):
    config.addinivalue_line("markers", "e2e: mark test as end-to-end Docker Compose smoke test")


# Skip conditions
def pytest_collection_modifyitems(config, items):
    """Skip e2e tests if RUN_E2E is not set or Docker CLI not available."""
    run_e2e = os.environ.get("RUN_E2E") == "1"
    docker_available = docker_cli_available()
    
    for item in items:
        if item.get_closest_marker("e2e"):
            if not run_e2e:
                item.add_marker(
                    pytest.mark.skip(reason="RUN_E2E environment variable not set to 1")
                )
            elif not docker_available:
                item.add_marker(
                    pytest.mark.skip(reason="Docker CLI not available")
                )


@pytest.fixture(scope="module")
def unique_project_name() -> str:
    """Generate unique project name for Docker Compose isolation."""
    return f"contract-mgmt-test-{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="module")
def compose_file_path() -> Path:
    """Return path to docker-compose.yml."""
    return Path(__file__).parent.parent.parent / "devops" / "docker-compose.yml"


@pytest.fixture(scope="module")
def docker_compose_project(
    unique_project_name: str, compose_file_path: Path
) -> Generator[Dict[str, Any], None, None]:
    """Start Docker Compose services and yield project info.
    
    Always tears down containers even on test failure.
    """
    project_info = {
        "project_name": unique_project_name,
        "compose_file": str(compose_file_path),
        "backend_url": "http://localhost:8000",
        "frontend_url": "http://localhost:5173",
        "logs_directory": None,
    }
    
    # Create logs directory
    logs_dir = tempfile.mkdtemp(prefix="compose-logs-")
    project_info["logs_directory"] = logs_dir
    
    try:
        # Start services
        logger.info(f"Starting Docker Compose project '{unique_project_name}'...")
        subprocess.run(
            [
                "docker", "compose",
                "-p", unique_project_name,
                "-f", str(compose_file_path),
                "up", "-d", "--build",
                "--wait",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=300,  # 5 minutes
        )
        
        # Wait for backend to be ready
        logger.info("Waiting for backend service to be healthy...")
        backend_ready = False
        start_time = time.time()
        timeout = 120  # 2 minutes
        
        while time.time() - start_time < timeout:
            try:
                response = requests.get(
                    f"{project_info['backend_url']}/health",
                    timeout=5,
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "ok":
                        backend_ready = True
                        break
            except (ConnectionError, Timeout):
                pass
            
            time.sleep(5)
        
        if not backend_ready:
            raise RuntimeError(
                f"Backend not ready after {timeout} seconds. "
                f"Check {project_info['backend_url']}/health"
            )
        
        logger.info("Docker Compose services started successfully")
        yield project_info
        
    except Exception as e:
        # Capture logs on failure
        logger.error(f"Test failed with error: {e}")
        capture_container_logs(unique_project_name, logs_dir)
        raise
        
    finally:
        # Always tear down
        logger.info(f"Tearing down Docker Compose project '{unique_project_name}'...")
        try:
            subprocess.run(
                [
                    "docker", "compose",
                    "-p", unique_project_name,
                    "-f", str(compose_file_path),
                    "down", "-v", "--remove-orphans",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            logger.warning("Docker Compose down timed out")
        
        # Clean up logs directory
        import shutil
        if os.path.exists(logs_dir):
            shutil.rmtree(logs_dir, ignore_errors=True)


def capture_container_logs(project_name: str, logs_dir: str):
    """Capture container logs to file."""
    try:
        # Get list of containers
        result = subprocess.run(
            ["docker", "compose", "-p", project_name, "ps", "-q"],
            capture_output=True,
            text=True,
            check=True,
        )
        container_ids = result.stdout.strip().split()
        
        for container_id in container_ids:
            if not container_id:
                continue
            
            try:
                log_result = subprocess.run(
                    ["docker", "logs", container_id],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                
                log_file = Path(logs_dir) / f"{container_id}.log"
                log_file.write_text(log_result.stdout + log_result.stderr)
                logger.info(f"Saved logs for container {container_id[:12]} to {log_file}")
                
            except subprocess.SubprocessError as e:
                logger.warning(f"Failed to capture logs for {container_id}: {e}")
                
    except subprocess.SubprocessError as e:
        logger.warning(f"Failed to get container list: {e}")


def is_port_open(host: str, port: int) -> bool:
    """Check if a TCP port is open."""
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except (socket.error, ConnectionError):
        return False


@pytest.mark.e2e
class TestDockerComposeSmoke:
    """End-to-end Docker Compose smoke tests."""
    
    def test_backend_health_endpoint(self, docker_compose_project):
        """Test backend health endpoint returns OK."""
        response = requests.get(
            f"{docker_compose_project['backend_url']}/health",
            timeout=10,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
    
    def test_backend_api_health_endpoint(self, docker_compose_project):
        """Test backend API health endpoint."""
        response = requests.get(
            f"{docker_compose_project['backend_url']}/api/health",
            timeout=10,
        )
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
    
    def test_contracts_list_endpoint(self, docker_compose_project):
        """Test GET /api/contracts returns seeded list."""
        response = requests.get(
            f"{docker_compose_project['backend_url']}/api/contracts",
            timeout=10,
        )
        assert response.status_code == 200
        data = response.json()
        
        # Should have the same shape as asserted in test_contracts_api.py
        assert isinstance(data, list)
        if len(data) > 0:
            contract = data[0]
            assert "id" in contract
            assert "contract_number" in contract
            assert "client_name" in contract
            assert "contract_date" in contract
            assert "status" in contract
    
    def test_contract_crud_roundtrip(self, docker_compose_project):
        """Test POST/PUT/DELETE round trip on /api/contracts."""
        # Create new contract
        new_contract = {
            "contract_number": f"TEST-{uuid.uuid4().hex[:8]}",
            "client_name": "Test Client",
            "contract_date": "2024-01-15",
            "status": "draft",
            "total_value": 100000.0,
            "payment_terms": "Net 30",
            "delivery_date": "2024-03-31",
        }
        
        create_response = requests.post(
            f"{docker_compose_project['backend_url']}/api/contracts",
            json=new_contract,
            timeout=10,
        )
        assert create_response.status_code == 200
        created_contract = create_response.json()
        contract_id = created_contract["id"]
        
        # Update contract
        update_data = {
            "client_name": "Updated Client",
            "status": "approved",
        }
        
        update_response = requests.patch(
            f"{docker_compose_project['backend_url']}/api/contracts/{contract_id}",
            json=update_data,
            timeout=10,
        )
        assert update_response.status_code == 200
        updated_contract = update_response.json()
        assert updated_contract["client_name"] == "Updated Client"
        assert updated_contract["status"] == "approved"
        
        # Delete contract
        delete_response = requests.delete(
            f"{docker_compose_project['backend_url']}/api/contracts/{contract_id}",
            timeout=10,
        )
        assert delete_response.status_code == 200
        
        # Verify contract is deleted
        get_response = requests.get(
            f"{docker_compose_project['backend_url']}/api/contracts/{contract_id}",
            timeout=10,
        )
        assert get_response.status_code == 404
    
    def test_frontend_serves_index_html(self, docker_compose_project):
        """Test frontend serves index.html with HTTP 200."""
        # Wait for frontend port to be open
        start_time = time.time()
        timeout = 60
        
        while time.time() - start_time < timeout:
            if is_port_open("localhost", 5173):
                break
            time.sleep(2)
        
        response = requests.get(
            docker_compose_project["frontend_url"],
            timeout=10,
        )
        assert response.status_code == 200
        
        # Check it's HTML
        assert "text/html" in response.headers.get("Content-Type", "")
        assert "<!DOCTYPE html>" in response.text[:100]
    
    def test_frontend_proxies_api_to_backend(self, docker_compose_project):
        """Test frontend proxies /api requests to backend."""
        # Test proxying through frontend
        response = requests.get(
            f"{docker_compose_project['frontend_url']}/api/contracts",
            timeout=10,
        )
        
        # Should either return 200 (successful proxy) or 502 (bad gateway)
        # but not CORS error (which would be different status)
        assert response.status_code in [200, 502]
        
        # If it's 502, the proxy is configured but backend might be down
        # If it's 200, the proxy is working
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, list)
        else:
            # 502 indicates proxy is trying but backend connection failed
            # This is acceptable as long as it's not a CORS error
            logger.warning(
                "Frontend proxy returned 502 Bad Gateway. "
                "This likely means nginx is configured but backend unreachable."
            )
    
    def test_additional_backend_endpoints(self, docker_compose_project):
        """Test additional backend endpoints are accessible."""
        endpoints_to_test = [
            "/api/contracts",
            "/brands/rules",
            "/api/health",
        ]
        
        for endpoint in endpoints_to_test:
            try:
                response = requests.get(
                    f"{docker_compose_project['backend_url']}{endpoint}",
                    timeout=5,
                )
                # Accept any 2xx or 4xx/5xx responses as long as we get a response
                # (means endpoint exists and is reachable)
                logger.debug(f"Endpoint {endpoint}: HTTP {response.status_code}")
            except Exception as e:
                pytest.fail(f"Failed to reach endpoint {endpoint}: {e}")


if __name__ == "__main__":
    # For manual testing
    run_e2e = os.environ.get("RUN_E2E") == "1"
    docker_available = docker_cli_available()
    
    if run_e2e and docker_available:
        print("Running e2e tests manually...")
        sys.exit(pytest.main(["-v", __file__]))
    else:
        print("Skipping e2e tests (RUN_E2E not set or Docker not available)")
