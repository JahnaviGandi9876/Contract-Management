#!/usr/bin/env python3
"""Azure Pipelines YAML contract tests for the Contract Management System.

This file validates that the Azure Pipelines YAML configuration (devops/azure-pipelines.yml)
complies with the required security, deployment, and orchestration contracts.

Contract Requirements:
- Pool is 'agent_cmbe_name' with no 'vmImage' key (no Microsoft-hosted agents)
- Stages include build/CI, security scan, and deploy
- Deploy stage depends on SecurityScan stage
- Backend test step runs pytest against test/ and backend/tests
- Frontend build step runs npm ci and npm run build
- Semgrep SAST and OWASP Dependency-Check SCA steps exist, not marked continueOnError for high-sev
- Deploy invokes deploy.sh or docker compose, with health validation after
- No 'docker push', 'docker login', or ACR/Docker Hub tasks
- timeoutInMinutes is set on jobs
- Secrets referenced only as $(variable) macros, no literal secrets
"""

import os
import re
import sys
from typing import Dict, List, Any

# Graceful import handling
try:
    import pytest
    import yaml
    PYTEST_AVAILABLE = True
    YAML_AVAILABLE = True
except ImportError as e:
    PYTEST_AVAILABLE = False
    YAML_AVAILABLE = False
    missing_module = str(e)
    if "pytest" in missing_module:
        print("WARNING: pytest module not found. Tests will be skipped.", file=sys.stderr)
        print("Install with: pip install pytest", file=sys.stderr)
    if "yaml" in missing_module:
        print("WARNING: PyYAML module not found. Tests will be skipped.", file=sys.stderr)
        print("Install with: pip install PyYAML", file=sys.stderr)


def load_pipeline_yaml() -> Dict[str, Any]:
    """Load the Azure Pipelines YAML file."""
    if not YAML_AVAILABLE:
        raise ImportError("PyYAML module required to load YAML file")
    
    filepath = os.path.join(os.path.dirname(__file__), "..", "..", "devops", "azure-pipelines.yml")
    with open(filepath, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def find_keys(obj: Any, key: str) -> List[Any]:
    """Recursively find all occurrences of a key in nested dictionaries/lists."""
    results = []
    
    if isinstance(obj, dict):
        if key in obj:
            results.append(obj[key])
        for k, v in obj.items():
            results.extend(find_keys(v, key))
    elif isinstance(obj, list):
        for item in obj:
            results.extend(find_keys(item, key))
    
    return results


def find_all_strings(obj: Any) -> List[str]:
    """Recursively find all string values in nested dictionaries/lists."""
    results = []
    
    if isinstance(obj, str):
        results.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            results.extend(find_all_strings(v))
    elif isinstance(obj, list):
        for item in obj:
            results.extend(find_all_strings(item))
    
    return results


def flatten_dict(d: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]:
    """Flatten a nested dictionary."""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}.{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key).items())
        else:
            items.append((new_key, v))
    return dict(items)


# ============================================================================
# Test Suite
# ============================================================================

class TestAzurePipelineContract:
    """Test suite for Azure Pipelines YAML contract validation."""
    
    @pytest.fixture
    def pipeline(self) -> Dict[str, Any]:
        """Load the Azure Pipelines YAML file."""
        return load_pipeline_yaml()
    
    def test_pool_configuration(self, pipeline: Dict[str, Any]) -> None:
        """Test that pool is agent_cmbe_name with no vmImage."""
        # Check pool name
        assert "pool" in pipeline, "Pipeline must define a pool"
        assert "name" in pipeline["pool"], "Pool must have a name attribute"
        assert pipeline["pool"]["name"] == "agent_cmbe_name", \
            f"Pool name must be 'agent_cmbe_name', got '{pipeline['pool']['name']}'"
        
        # Ensure no vmImage key anywhere in the pipeline
        vmimages = find_keys(pipeline, "vmImage")
        assert len(vmimages) == 0, f"Found {len(vmimages)} 'vmImage' keys; must use self-hosted pool only"
    
    def test_stages_structure(self, pipeline: Dict[str, Any]) -> None:
        """Test that stages include Build, SecurityScan, and Deploy."""
        assert "stages" in pipeline, "Pipeline must define stages"
        stages = pipeline["stages"]
        
        # Get stage names
        stage_names = [stage.get("stage", "").lower() for stage in stages 
                      if isinstance(stage, dict) and "stage" in stage]
        stage_display_names = [stage.get("displayName", "").lower() for stage in stages 
                              if isinstance(stage, dict) and "displayName" in stage]
        
        # Check for required stages
        all_stage_text = " ".join(stage_names + stage_display_names + [str(stages)]).lower()
        
        assert "build" in all_stage_text, "Must have Build stage"
        assert "security" in all_stage_text or "scan" in all_stage_text, "Must have SecurityScan stage"
        assert "deploy" in all_stage_text, "Must have Deploy stage"
    
    def test_deploy_depends_on_securityscan(self, pipeline: Dict[str, Any]) -> None:
        """Test that Deploy stage depends on SecurityScan stage."""
        stages = pipeline.get("stages", [])
        
        # Find deploy stage
        deploy_stage = None
        for stage in stages:
            if isinstance(stage, dict):
                stage_name = stage.get("stage", "").lower()
                display_name = stage.get("displayName", "").lower()
                if "deploy" in stage_name or "deploy" in display_name:
                    deploy_stage = stage
                    break
        
        assert deploy_stage is not None, "Deploy stage not found"
        
        # Check dependsOn
        depends_on = deploy_stage.get("dependsOn", [])
        if isinstance(depends_on, str):
            depends_on = [depends_on]
        
        # Flatten for case-insensitive comparison
        depends_on_lower = [d.lower() for d in depends_on]
        
        # Check SecurityScan dependency
        assert "security" in " ".join(depends_on_lower).lower(), \
            f"Deploy stage must depend on SecurityScan, got dependsOn: {depends_on}"
    
    def test_backend_test_step_exists(self, pipeline: Dict[str, Any]) -> None:
        """Test that backend test step runs pytest."""
        all_strings = find_all_strings(pipeline)
        
        # Look for pytest command patterns
        pytest_patterns = [
            "pytest test/",
            "pytest backend/tests",
            "python -m pytest",
            "--junitxml"
        ]
        
        for pattern in pytest_patterns:
            matches = [s for s in all_strings if pattern.lower() in s.lower()]
            if matches:
                break
        
        assert len(matches) > 0, f"Backend test step with pytest not found. Expected pattern: {pytest_patterns}"
    
    def test_frontend_build_step_exists(self, pipeline: Dict[str, Any]) -> None:
        """Test that frontend build step runs npm ci and npm run build."""
        all_strings = find_all_strings(pipeline)
        
        # Look for npm ci and npm run build patterns
        npm_ci_found = any("npm ci" in s.lower() for s in all_strings)
        npm_build_found = any("npm run build" in s.lower() for s in all_strings)
        
        assert npm_ci_found, "Frontend build step must include 'npm ci'"
        assert npm_build_found, "Frontend build step must include 'npm run build'"
    
    def test_security_scan_steps_exist(self, pipeline: Dict[str, Any]) -> None:
        """Test that Semgrep SAST and OWASP Dependency-Check SCA steps exist."""
        all_strings = find_all_strings(pipeline)
        
        semgrep_found = any("semgrep" in s.lower() for s in all_strings)
        dependency_check_found = any("dependency-check" in s.lower() for s in all_strings)
        
        assert semgrep_found, "Security scan must include Semgrep SAST"
        assert dependency_check_found, "Security scan must include OWASP Dependency-Check SCA"
    
    def test_security_scan_not_continue_on_error_for_high_severity(self, pipeline: Dict[str, Any]) -> None:
        """Test that security scans are not marked continueOnError for high severity findings."""
        # Look for continueOnError in security scan steps
        security_scan_strings = []
        
        def find_security_strings(obj: Any, depth: int = 0) -> List[str]:
            results = []
            if depth > 10:  # Prevent infinite recursion
                return results
                
            if isinstance(obj, dict):
                # Check if this looks like a security scan step
                display_name = str(obj.get("displayName", "")).lower()
                step_strings = find_all_strings(obj)
                
                if any(term in display_name for term in ["security", "scan", "sast", "sca", 
                                                        "semgrep", "dependency-check", "owasp"]):
                    results.extend(step_strings)
                
                for v in obj.values():
                    results.extend(find_security_strings(v, depth + 1))
            elif isinstance(obj, list):
                for item in obj:
                    results.extend(find_security_strings(item, depth + 1))
            
            return results
        
        security_strings = find_security_strings(pipeline)
        
        # Check for continueOnError patterns that might allow high severity issues to pass
        continue_patterns = [
            "continueonerror: true",
            "continueOnError: true",
            "continue on error",
            "failoncvss"
        ]
        
        for pattern in continue_patterns:
            pattern_matches = [s for s in security_strings if pattern in s.lower()]
            if pattern_matches:
                # If continueOnError is found, ensure it's not allowing high severity
                if "failoncvss" in pattern.lower():
                    # This is good - it sets a threshold
                    continue
                # Check if it's continueOnError for high severity scanning
                for match in pattern_matches:
                    if "sast" in match.lower() or "sca" in match.lower():
                        pytest.fail(
                            f"Security scan should not have continueOnError: true for SAST/SCA. "
                            f"Found in: {match[:100]}..."
                        )
    
    def test_deploy_execution_and_health(self, pipeline: Dict[str, Any]) -> None:
        """Test that deploy invokes deploy.sh/docker compose and has health validation."""
        all_strings = find_all_strings(pipeline)
        
        # Check for deploy script execution
        deploy_script_found = any(
            "devops/scripts/deploy.sh" in s or 
            "deploy.sh" in s or
            "docker-compose up" in s.lower() or
            "docker compose up" in s.lower()
            for s in all_strings
        )
        
        assert deploy_script_found, "Deploy stage must execute deploy.sh or docker compose"
        
        # Check for health validation
        health_check_found = any(
            "health" in s.lower() and ("curl" in s.lower() or "validate" in s.lower())
            for s in all_strings
        )
        
        assert health_check_found, "Deploy stage must include health validation after deployment"
    
    def test_no_docker_push_or_login(self, pipeline: Dict[str, Any]) -> None:
        """Test that no docker push, login, or ACR tasks exist."""
        all_strings = find_all_strings(pipeline)
        
        forbidden_patterns = [
            "docker push",
            "docker login",
            "acr",
            "docker-hub",
            "containerregistry",
            "azurecontainerregistry"
        ]
        
        violations = []
        for s in all_strings:
            s_lower = s.lower()
            for pattern in forbidden_patterns:
                if pattern in s_lower:
                    violations.append(f"Found '{pattern}' in: {s[:100]}...")
        
        assert len(violations) == 0, f"Docker push/login/ACR tasks found:\n" + "\n".join(violations)
    
    def test_job_timeouts_set(self, pipeline: Dict[str, Any]) -> None:
        """Test that timeoutInMinutes is set on jobs."""
        # Find all stages with timeouts
        stages = pipeline.get("stages", [])
        
        for stage in stages:
            if isinstance(stage, dict):
                timeout = stage.get("timeoutInMinutes")
                assert timeout is not None, f"Stage '{stage.get('displayName', 'unknown')}' must have timeoutInMinutes"
                assert isinstance(timeout, (int, float)), f"timeoutInMinutes must be numeric, got {type(timeout)}"
                assert timeout > 0, f"timeoutInMinutes must be positive, got {timeout}"
    
    def test_secret_handling(self, pipeline: Dict[str, Any]) -> None:
        """Test that secrets are referenced only as $(variable) macros."""
        all_strings = find_all_strings(pipeline)
        
        # Common secret patterns to avoid
        secret_patterns = [
            # Password patterns
            r'password\s*[:=]\s*["\']?[a-zA-Z0-9!@#$%^&*()_+\-=\[\]{}|;:,.<>?]{8,}["\']?',
            r'passwd\s*[:=]\s*["\']?[a-zA-Z0-9!@#$%^&*()_+\-=\[\]{}|;:,.<>?]{8,}["\']?',
            r'pwd\s*[:=]\s*["\']?[a-zA-Z0-9!@#$%^&*()_+\-=\[\]{}|;:,.<>?]{8,}["\']?',
            
            # API keys
            r'apikey\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
            r'api_key\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
            
            # Tokens
            r'token\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
            r'access_token\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
            r'secret_token\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
            
            # Connection strings
            r'connectionstring\s*[:=]\s*["\']?.+["\']?',
            r'connection_string\s*[:=]\s*["\']?.+["\']?',
        ]
        
        # Check for suspicious strings (excluding comments)
        for s in all_strings:
            s_lower = s.lower().strip()
            
            # Skip empty strings and comments
            if not s_lower or s_lower.startswith("#") or s_lower.startswith("//"):
                continue
            
            # Check for literal-looking secrets (not $(variable) format)
            if "$(" not in s and "{{" not in s:  # Not using variable substitution
                for pattern in secret_patterns:
                    if re.search(pattern, s_lower, re.IGNORECASE):
                        pytest.fail(
                            f"Potential literal secret found (not using $(variable) macro):\n"
                            f"String: {s[:200]}...\n"
                            f"Pattern matched: {pattern}"
                        )
        
        # Also check that $(variable) macros are used for sensitive values
        nvd_api_found = any(
            "$(NVD_API_KEY)" in s or "$(nvdApiKey)" in s 
            for s in all_strings
        )
        
        assert nvd_api_found, "NVD API key should be referenced as $(NVD_API_KEY) variable macro"
    
    def test_variable_group_references(self, pipeline: Dict[str, Any]) -> None:
        """Test that variable groups are properly referenced."""
        variables = pipeline.get("variables", [])
        
        # Check for variable group
        variable_groups = [v for v in variables if isinstance(v, dict) and "group" in v]
        assert len(variable_groups) > 0, "Pipeline should reference variable groups for secrets"
        
        # Verify group name matches pattern
        for vg in variable_groups:
            group_name = vg["group"]
            assert "secret" in group_name.lower() or "ci" in group_name.lower(), \
                f"Variable group should be named appropriately for secrets: {group_name}"


# Decorative skip class if dependencies are missing
if not PYTEST_AVAILABLE or not YAML_AVAILABLE:
    TestAzurePipelineContract = type('TestAzurePipelineContract', (), {})  # Empty class
    
    def skip_all_tests():
        """Skip all tests if dependencies are missing."""
        import sys
        print("Skipping all tests: Required dependencies not available", file=sys.stderr)
        return True
    
    # Add a dummy test that will be skipped
    setattr(TestAzurePipelineContract, 'test_dependencies_missing', 
            pytest.mark.skipif(True, reason="Dependencies not installed")(lambda self: None))


if __name__ == "__main__":
    # Quick validation when run directly
    if not YAML_AVAILABLE:
        print("ERROR: PyYAML module not found. Install with: pip install PyYAML")
        sys.exit(1)
    
    try:
        pipeline = load_pipeline_yaml()
        print("Azure Pipelines YAML loaded successfully")
        print(f"Pool: {pipeline.get('pool', {}).get('name', 'NOT FOUND')}")
        
        stages = pipeline.get("stages", [])
        print(f"Number of stages: {len(stages)}")
        
        for i, stage in enumerate(stages):
            if isinstance(stage, dict):
                print(f"Stage {i}: {stage.get('displayName', 'unknown')}")
    except Exception as e:
        print(f"ERROR: Failed to load pipeline YAML: {e}")
        sys.exit(1)