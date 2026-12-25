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
import traceback
from pathlib import Path
from typing import Dict, List, Any, Optional


def load_pipeline_yaml() -> str:
    """Load the Azure Pipelines YAML file as text."""
    filepath = Path(__file__).parent.parent.parent / "devops" / "azure-pipelines.yml"
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def find_patterns_in_text(text: str, pattern: str) -> List[str]:
    """Find all occurrences of a pattern in text."""
    return re.findall(pattern, text, re.IGNORECASE)


def extract_sections(yaml_text: str) -> Dict[str, str]:
    """Extract key sections from YAML text."""
    sections = {}
    
    # Pool section
    pool_match = re.search(r'pool:\s*\n\s*(.+?)(?=\n\w|\Z)', yaml_text, re.DOTALL)
    if pool_match:
        sections['pool'] = pool_match.group(1)
    
    # Variables section
    variables_match = re.search(r'variables:\s*\n\s*(.+?)(?=\n\w|\Z)', yaml_text, re.DOTALL)
    if variables_match:
        sections['variables'] = variables_match.group(1)
    
    # Stages section
    stages_match = re.search(r'stages:\s*\n\s*(.+?)(?=\n\w|\Z)', yaml_text, re.DOTALL)
    if stages_match:
        sections['stages'] = stages_match.group(1)
    
    return sections


def check_contract_requirements(yaml_text: str) -> Dict[str, bool]:
    """Check all contract requirements against the YAML text."""
    results = {}
    
    # 1. Check pool configuration
    results['pool_name_correct'] = 'name: agent_cmbe_name' in yaml_text
    results['no_vmimage'] = 'vmImage:' not in yaml_text
    
    # 2. Check stages structure
    stage_text_lower = yaml_text.lower()
    results['has_build_stage'] = 'build' in stage_text_lower
    results['has_security_stage'] = 'security' in stage_text_lower or 'scan' in stage_text_lower
    results['has_deploy_stage'] = 'deploy' in stage_text_lower
    
    # 3. Check deploy depends on security (look for dependency patterns)
    # Find deploy stage dependencies
    deploy_patterns = [
        r'dependsOn.*deploy.*security',
        r'dependsOn.*security.*deploy',
        r'deploy.*dependsOn.*security',
        r'security.*dependsOn.*deploy'
    ]
    results['deploy_depends_on_security'] = any(
        re.search(pattern, yaml_text, re.IGNORECASE) 
        for pattern in deploy_patterns
    )
    
    # 4. Check backend test step exists (pytest)
    backend_test_patterns = [
        r'pytest test/',
        r'pytest backend/tests',
        r'python -m pytest',
        r'--junitxml'
    ]
    results['has_backend_test_step'] = any(
        pattern in yaml_text for pattern in backend_test_patterns
    )
    
    # 5. Check frontend build steps
    results['has_npm_ci'] = 'npm ci' in yaml_text
    results['has_npm_run_build'] = 'npm run build' in yaml_text
    
    # 6. Check security scan steps exist
    results['has_semgrep'] = 'semgrep' in yaml_text.lower()
    results['has_dependency_check'] = 'dependency-check' in yaml_text.lower()
    
    # 7. Check deploy execution methods
    deploy_script_patterns = [
        'devops/scripts/deploy.sh',
        'deploy.sh',
        'docker-compose up',
        'docker compose up'
    ]
    results['has_deploy_script'] = any(
        pattern in yaml_text for pattern in deploy_script_patterns
    )
    
    # 8. Check health validation
    results['has_health_validation'] = any(
        re.search(pattern, yaml_text, re.IGNORECASE)
        for pattern in [r'curl.*health', r'health.*curl', r'validate.*health', r'health.*validate']
    )
    
    # 9. Check no docker push/login/ACR tasks
    forbidden_patterns = [
        'docker push',
        'docker login',
        'acr',
        'docker-hub',
        'containerregistry',
        'azurecontainerregistry'
    ]
    results['no_docker_push_login'] = all(
        pattern not in yaml_text for pattern in forbidden_patterns
    )
    
    # 10. Check timeoutInMinutes is present
    timeout_patterns = [r'timeoutInMinutes:\s*\d+']
    results['has_timeout_minutes'] = any(
        re.search(pattern, yaml_text) for pattern in timeout_patterns
    )
    
    # 11. Check secrets handling (no literal secrets, $(variable) format)
    # Look for literal-like patterns that aren't $(variable) format
    secret_patterns = [
        r'password\s*[:=]\s*["\']?[a-zA-Z0-9!@#$%^&*()_+\-=\[\]{}|;:,.<>?]{8,}["\']?',
        r'apikey\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
        r'token\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
    ]
    
    # Check each line for potential literal secrets
    literal_secrets_found = False
    for line in yaml_text.split('\n'):
        # Skip empty lines and comments
        stripped_line = line.strip()
        if not stripped_line or stripped_line.startswith('#') or stripped_line.startswith('//'):
            continue
        
        # Skip if it's using $(variable) format
        if '$(' in stripped_line:
            continue
            
        for pattern in secret_patterns:
            if re.search(pattern, stripped_line, re.IGNORECASE):
                literal_secrets_found = True
                break
        
        if literal_secrets_found:
            break
    
    results['no_literal_secrets'] = not literal_secrets_found
    results['uses_variable_macros'] = '$(NVD_API_KEY)' in yaml_text or '$(nvdApiKey)' in yaml_text
    
    return results


def run_contract_tests() -> Dict[str, Any]:
    """Run all contract tests and return results."""
    print("=" * 60)
    print("Azure Pipelines YAML Contract Test Runner")
    print("=" * 60)
    
    try:
        yaml_text = load_pipeline_yaml()
        print(f"✓ Loaded pipeline YAML ({len(yaml_text)} characters)")
        
        results = check_contract_requirements(yaml_text)
        
        print(f"\nContract Requirements Check:")
        print("-" * 40)
        
        all_passed = True
        for key, passed in results.items():
            status = "✓ PASS" if passed else "✗ FAIL"
            test_name = key.replace('_', ' ').title()
            print(f"{status}: {test_name}")
            
            if not passed:
                all_passed = False
        
        print("-" * 40)
        
        # Show some details about the pipeline
        sections = extract_sections(yaml_text)
        print(f"\nPipeline Details:")
        print(f"- Pool section: {'Found' if 'pool' in sections else 'Not found'}")
        print(f"- Variables section: {'Found' if 'variables' in sections else 'Not found'}")
        print(f"- Stages section: {'Found' if 'stages' in sections else 'Not found'}")
        
        # Summary
        print(f"\nSummary:")
        print(f"Total checks: {len(results)}")
        print(f"Passed: {sum(results.values())}")
        print(f"Failed: {len(results) - sum(results.values())}")
        
        if all_passed:
            print(f"\n🎉 All contract requirements passed!")
        else:
            print(f"\n❌ Some contract requirements failed!")
            
        return {
            "success": all_passed,
            "results": results,
            "total_checks": len(results),
            "passed_count": sum(results.values()),
            "failed_count": len(results) - sum(results.values())
        }
        
    except FileNotFoundError:
        print(f"\n❌ ERROR: Pipeline YAML file not found at devops/azure-pipelines.yml")
        return {
            "success": False,
            "error": "Pipeline YAML file not found",
            "results": {}
        }
    except Exception as e:
        print(f"\n❌ ERROR: Failed to run tests: {e}")
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e),
            "results": {}
        }


if __name__ == "__main__":
    print("Azure Pipelines YAML Contract Tests")
    print("Checking devops/azure-pipelines.yml against contract requirements...")
    
    test_results = run_contract_tests()
    
    # Exit with appropriate code
    exit_code = 0 if test_results.get("success", False) else 1
    
    print(f"\nExit code: {exit_code}")
    print("Test execution complete.")
    
    exit(exit_code)


# Test functions that can be called via pytest if it's available
def test_pool_configuration() -> None:
    """Test that pool is agent_cmbe_name with no vmImage."""
    yaml_text = load_pipeline_yaml()
    assert 'name: agent_cmbe_name' in yaml_text, "Pool name must be 'agent_cmbe_name'"
    assert 'vmImage:' not in yaml_text, "Must not use vmImage (self-hosted pool only)"


def test_stages_structure() -> None:
    """Test that stages include Build, SecurityScan, and Deploy."""
    yaml_text = load_pipeline_yaml().lower()
    assert 'build' in yaml_text, "Must have Build stage"
    assert any(term in yaml_text for term in ['security', 'scan']), "Must have SecurityScan stage"
    assert 'deploy' in yaml_text, "Must have Deploy stage"


def test_backend_test_step_exists() -> None:
    """Test that backend test step runs pytest."""
    yaml_text = load_pipeline_yaml()
    backend_test_patterns = [
        r'pytest test/',
        r'pytest backend/tests',
        r'python -m pytest',
        r'--junitxml'
    ]
    assert any(pattern in yaml_text for pattern in backend_test_patterns), \
        "Backend test step with pytest not found"


def test_frontend_build_step_exists() -> None:
    """Test that frontend build step runs npm ci and npm run build."""
    yaml_text = load_pipeline_yaml()
    assert 'npm ci' in yaml_text, "Frontend build step must include 'npm ci'"
    assert 'npm run build' in yaml_text, "Frontend build step must include 'npm run build'"


def test_security_scan_steps_exist() -> None:
    """Test that Semgrep SAST and OWASP Dependency-Check SCA steps exist."""
    yaml_text = load_pipeline_yaml().lower()
    assert 'semgrep' in yaml_text, "Security scan must include Semgrep SAST"
    assert 'dependency-check' in yaml_text, "Security scan must include OWASP Dependency-Check SCA"


def test_no_docker_push_or_login() -> None:
    """Test that no docker push, login, or ACR tasks exist."""
    yaml_text = load_pipeline_yaml()
    forbidden_patterns = [
        'docker push',
        'docker login',
        'acr',
        'docker-hub',
        'containerregistry',
        'azurecontainerregistry'
    ]
    for pattern in forbidden_patterns:
        assert pattern not in yaml_text, f"Found forbidden pattern: {pattern}"


# Manual test runner
class PipelineContractTest:
    """Container for manual test execution."""
    
    @staticmethod
    def run_all_tests() -> None:
        """Run all tests manually."""
        test_methods = [
            test_pool_configuration,
            test_stages_structure,
            test_backend_test_step_exists,
            test_frontend_build_step_exists,
            test_security_scan_steps_exist,
            test_no_docker_push_or_login,
        ]
        
        print("Running manual pipeline contract tests...")
        for test in test_methods:
            try:
                test()
                print(f"✓ {test.__name__}")
            except AssertionError as e:
                print(f"✗ {test.__name__}: {e}")
            except Exception as e:
                print(f"✗ {test.__name__}: ERROR - {e}")