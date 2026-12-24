"""Integration tests for backend health and CORS container contracts.

This module validates the contract between the backend API and container orchestration
tools (Docker Compose, deployment scripts), specifically:
1. Health endpoint compatibility with Docker HEALTHCHECK
2. CORS configuration via environment variables
3. Environment-only startup (no .env file dependency)

These tests use FastAPI TestClient to avoid requiring network access, Docker,
or external files, ensuring they run in under 10 seconds as required.
"""

import os
from unittest import mock

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.config import settings


class TestHealthEndpointContract:
    """Test the /health endpoint contract required by Docker HEALTHCHECK and deploy.sh."""
    
    def test_health_endpoint_returns_200_with_status_ok(self):
        """GET /health returns HTTP 200 with JSON {"status":"ok"}."""
        client = TestClient(app)
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data == {"status": "ok", "service": settings.app_name}
    
    def test_api_health_endpoint_returns_200_with_status_ok(self):
        """GET /api/health returns HTTP 200 with JSON {"status":"ok"}."""
        client = TestClient(app)
        response = client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data == {"status": "ok", "service": settings.app_name}
    
    def test_health_endpoint_contract_for_docker_healthcheck(self):
        """Validate the exact contract used by Docker HEALTHCHECK."""
        client = TestClient(app)
        response = client.get("/health")
        
        # Contract requirements:
        # 1. HTTP 200 status
        # 2. JSON response with "status":"ok"
        # 3. Response must be parseable JSON (not plaintext/html)
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        data = response.json()
        assert "status" in data
        assert data["status"] == "ok"


class TestCorsConfigurationContract:
    """Test CORS configuration via environment variables."""
    
    def test_cors_preflight_for_localhost_5173(self):
        """OPTIONS request from Origin http://localhost:5173 returns Access-Control-Allow-Origin."""
        client = TestClient(app)
        headers = {
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        }
        
        response = client.options("/api/contracts", headers=headers)
        
        # Preflight should succeed with 200 or 204
        assert response.status_code in (200, 204)
        # CORS headers should be present
        assert "access-control-allow-origin" in response.headers
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert "access-control-allow-methods" in response.headers
        assert "access-control-allow-headers" in response.headers
    
    def test_cors_get_request_for_localhost_5173(self):
        """GET request from Origin http://localhost:5173 succeeds with CORS headers."""
        client = TestClient(app)
        headers = {"Origin": "http://localhost:5173"}
        
        response = client.get("/api/contracts", headers=headers)
        
        # Should succeed
        assert response.status_code == 200
        # CORS headers should be present
        assert "access-control-allow-origin" in response.headers
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    
    def test_default_cors_origins_includes_localhost_5173(self):
        """Default CORS_ORIGINS includes http://localhost:5173."""
        # Check the default configuration
        default_origins = settings.cors_origins
        assert "http://localhost:5173" in default_origins
        assert "http://127.0.0.1:5173" in default_origins


class TestCorsEnvironmentOverrideContract:
    """Test CORS_ORIGINS environment variable override contract."""
    
    def test_cors_origins_environment_override_respected(self):
        """CORS_ORIGINS environment variable override is honoured."""
        test_origins = "https://example.com,https://staging.example.com"
        
        with mock.patch.dict(os.environ, {"CORS_ORIGINS": test_origins}):
            # Need to reload settings to pick up the environment change
            from importlib import reload
            import app.config
            reload(app.config)
            
            # Get fresh settings after environment change
            from app.config import settings as fresh_settings
            
            # Verify the override was applied
            assert fresh_settings.cors_origins == ("https://example.com", "https://staging.example.com")
            
            # Clean up by reloading original settings
            reload(app.config)
    
    def test_cors_with_custom_origin_environment(self):
        """CORS preflight works with custom origin from environment override."""
        test_origin = "https://custom-app.example.com"
        
        with mock.patch.dict(os.environ, {"CORS_ORIGINS": test_origin}):
            # Reload config to pick up environment change
            from importlib import reload
            import app.config
            import app.main
            reload(app.config)
            reload(app.main)
            
            # Get fresh app with updated CORS settings
            from app.main import app as fresh_app
            client = TestClient(fresh_app)
            
            headers = {
                "Origin": test_origin,
                "Access-Control-Request-Method": "GET",
            }
            
            response = client.options("/api/contracts", headers=headers)
            
            # Should succeed with CORS headers
            assert response.status_code in (200, 204)
            assert "access-control-allow-origin" in response.headers
            assert response.headers["access-control-allow-origin"] == test_origin
            
            # Clean up by reloading original modules
            reload(app.config)
            reload(app.main)
    
    def test_empty_cors_origins_environment_handled(self):
        """Empty CORS_ORIGINS environment variable is handled gracefully."""
        with mock.patch.dict(os.environ, {"CORS_ORIGINS": ""}):
            # Reload config to pick up environment change
            from importlib import reload
            import app.config
            reload(app.config)
            
            # Get fresh settings after environment change
            from app.config import settings as fresh_settings
            
            # Should result in empty tuple
            assert fresh_settings.cors_origins == tuple()
            
            # Clean up by reloading original settings
            reload(app.config)


class TestEnvironmentOnlyStartupContract:
    """Test app starts with only environment variables (no .env file)."""
    
    def test_app_starts_without_env_file(self):
        """Application can start without any .env file present."""
        # Temporarily unset any .env file that might be loaded
        with mock.patch.dict(os.environ, {}, clear=True):
            # Set only the minimal required environment variables
            os.environ.update({
                "APP_NAME": "Test Contract API",
                "APP_VERSION": "1.0.0",
                "CORS_ORIGINS": "http://localhost:5173"
            })
            
            # Try to import and create the app
            from importlib import reload
            import app.config
            import app.main
            reload(app.config)
            reload(app.main)
            
            from app.main import app as fresh_app
            client = TestClient(fresh_app)
            
            # Should be able to make a health check request
            response = client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            
            # Clean up
            reload(app.config)
            reload(app.main)
    
    def test_default_values_used_when_env_vars_not_set(self):
        """Default values are used when environment variables are not set."""
        # Clear all environment variables
        with mock.patch.dict(os.environ, {}, clear=True):
            # Reload config - should use defaults
            from importlib import reload
            import app.config
            reload(app.config)
            
            from app.config import settings as fresh_settings
            
            # Check defaults are used
            assert fresh_settings.app_name == "Contract Management API"
            assert fresh_settings.app_version == "0.1.0"
            assert fresh_settings.cors_origins == ("http://localhost:5173", "http://127.0.0.1:5173")
            
            # Clean up
            reload(app.config)


class TestContainerHealthCheckIntegration:
    """Integration tests validating container health check contracts."""
    
    def test_health_check_path_used_by_deploy_script(self):
        """Validate the health check path matches deploy.sh expectations."""
        # From deploy.sh inspection: it checks http://localhost:8000/health
        # The contract is that /health returns 200 with {"status":"ok"}
        client = TestClient(app)
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        # deploy.sh checks for successful HTTP response
        # The exact JSON structure {"status":"ok"} is what we're validating
        assert data["status"] == "ok"
    
    def test_health_response_structure_for_monitoring(self):
        """Health response structure is compatible with monitoring tools."""
        client = TestClient(app)
        response = client.get("/health")
        data = response.json()
        
        # Required fields for monitoring compatibility
        assert "status" in data
        assert "service" in data
        assert isinstance(data["status"], str)
        assert isinstance(data["service"], str)
        
        # Status should be machine-readable
        assert data["status"] in ["ok", "healthy", "unhealthy"]  # "ok" is our contract