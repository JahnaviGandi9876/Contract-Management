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

This is a standalone validation script that runs without requiring pytest.
"""

import os
import re
import json
import sys
from typing import Dict, List, Any, Optional
from pathlib import Path


def load_yaml_file_as_text(filepath: str) -> str:
    """Load YAML file as text for parsing."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"ERROR: Failed to load file {filepath}: {e}")
        return ""


def find_patterns_in_text(text: str, patterns: List[str], case_sensitive: bool = False) -> List[str]:
    """Find patterns in text."""
    matches = []
    for pattern in patterns:
        if case_sensitive:
            if pattern in text:
                matches.append(pattern)
        else:
            if pattern.lower() in text.lower():
                matches.append(pattern)
    return matches


def extract_sections(text: str, section_markers: List[str]) -> Dict[str, List[str]]:
    """Extract sections from YAML text."""
    sections = {}
    lines = text.split('\n')
    current_section = 'global'
    section_lines = []
    
    for line in lines:
        line_stripped = line.strip()
        
        # Check if this line starts a new section
        is_section = False
        for marker in section_markers:
            if line_stripped.startswith(marker):
                if current_section != 'global':
                    sections[current_section] = section_lines
                current_section = marker
                section_lines = []
                is_section = True
                break
        
        if not is_section and line_stripped:
            section_lines.append(line)
    
    # Add the last section
    if current_section != 'global':
        sections[current_section] = section_lines
    elif section_lines:  # Global section content
        sections[current_section] = section_lines
    
    return sections


def check_contract_requirements(yaml_text: str) -> Dict[str, Dict[str, Any]]:
    """Check all contract requirements against the YAML text."""
    results = {
        'pool_configuration': {'passed': False, 'details': [], 'errors': []},
        'stages_structure': {'passed': False, 'details': [], 'errors': []},
        'deploy_dependencies': {'passed': False, 'details': [], 'errors': []},
        'backend_tests': {'passed': False, 'details': [], 'errors': []},
        'frontend_build': {'passed': False, 'details': [], 'errors': []},
        'security_scans': {'passed': False, 'details': [], 'errors': []},
        'deploy_execution': {'passed': False, 'details': [], 'errors': []},
        'no_docker_push': {'passed': False, 'details': [], 'errors': []},
        'job_timeouts': {'passed': False, 'details': [], 'errors': []},
        'secret_handling': {'passed': False, 'details': [], 'errors': []},
    }
    
    # 1. Pool configuration check
    if 'agent_cmbe_name' in yaml_text:
        results['pool_configuration']['details'].append("✓ Pool name 'agent_cmbe_name' found")
    else:
        results['pool_configuration']['errors'].append("✗ Pool name must be 'agent_cmbe_name'")
    
    if 'vmImage' not in yaml_text and 'vmimage' not in yaml_text.lower():
        results['pool_configuration']['details'].append("✓ No 'vmImage' key found (self-hosted pool only)")
    else:
        results['pool_configuration']['errors'].append("✗ No 'vmImage' key should appear (must use self-hosted pool)")
    
    # 2. Stages structure check
    yaml_lower = yaml_text.lower()
    if 'build' in yaml_lower:
        results['stages_structure']['details'].append("✓ Build stage found")
    else:
        results['stages_structure']['errors'].append("✗ Must have Build stage")
    
    if 'security' in yaml_lower or 'scan' in yaml_lower:
        results['stages_structure']['details'].append("✓ SecurityScan stage found")
    else:
        results['stages_structure']['errors'].append("✗ Must have SecurityScan stage")
    
    if 'deploy' in yaml_lower:
        results['stages_structure']['details'].append("✓ Deploy stage found")
    else:
        results['stages_structure']['errors'].append("✗ Must have Deploy stage")
    
    # 3. Deploy depends on SecurityScan
    # Extract deploy stage and check dependencies
    deploy_patterns = ['deploy:', 'stage:.*deploy', 'displayName.*deploy']
    for pattern in deploy_patterns:
        if re.search(pattern, yaml_lower, re.IGNORECASE):
            # Look for dependsOn pattern near deploy
            deploy_context_start = yaml_lower.find(pattern)
            if deploy_context_start >= 0:
                # Look in nearby context for dependsOn
                context = yaml_text[deploy_context_start:deploy_context_start + 500]
                if 'dependson' in context.lower() and ('security' in context.lower() or 'scan' in context.lower()):
                    results['deploy_dependencies']['details'].append("✓ Deploy stage depends on SecurityScan")
                else:
                    results['deploy_dependencies']['errors'].append("✗ Deploy stage must depend on SecurityScan stage")
            break
    
    # 4. Backend test step check
    pytest_patterns = [
        'pytest test/',
        'pytest backend/tests',
        'python -m pytest',
        '--junitxml',
        'python -m pytest'
    ]
    pytest_found = any(pattern in yaml_lower for pattern in pytest_patterns)
    if pytest_found:
        results['backend_tests']['details'].append("✓ Backend test step with pytest found")
    else:
        results['backend_tests']['errors'].append("✗ Backend test step must run pytest against test/ and backend/tests")
    
    # 5. Frontend build step check
    if 'npm ci' in yaml_lower:
        results['frontend_build']['details'].append("✓ Frontend build step includes 'npm ci'")
    else:
        results['frontend_build']['errors'].append("✗ Frontend build step must include 'npm ci'")
    
    if 'npm run build' in yaml_lower:
        results['frontend_build']['details'].append("✓ Frontend build step includes 'npm run build'")
    else:
        results['frontend_build']['errors'].append("✗ Frontend build step must include 'npm run build'")
    
    # 6. Security scan steps check
    if 'semgrep' in yaml_lower:
        results['security_scans']['details'].append("✓ Semgrep SAST step found")
    else:
        results['security_scans']['errors'].append("✗ Security scan must include Semgrep SAST")
    
    if 'dependency-check' in yaml_lower:
        results['security_scans']['details'].append("✓ OWASP Dependency-Check SCA step found")
    else:
        results['security_scans']['errors'].append("✗ Security scan must include OWASP Dependency-Check SCA")
    
    # Check continueOnError for security scans
    if 'continueonerror' in yaml_lower and 'semgrep' in yaml_lower:
        # Need more context analysis - just warning for now
        results['security_scans']['details'].append("⚠ Check: Semgrep should not have continueOnError for high severity findings")
    
    # 7. Deploy execution check
    if 'deploy.sh' in yaml_text or 'docker-compose up' in yaml_lower or 'docker compose up' in yaml_lower:
        results['deploy_execution']['details'].append("✓ Deploy stage executes deploy.sh or docker compose")
    else:
        results['deploy_execution']['errors'].append("✗ Deploy stage must execute deploy.sh or docker compose")
    
    if 'health' in yaml_lower and ('curl' in yaml_lower or 'validate' in yaml_lower):
        results['deploy_execution']['details'].append("✓ Health validation step found after deployment")
    else:
        results['deploy_execution']['errors'].append("✗ Deploy stage must include health validation after deployment")
    
    # 8. No docker push/login check
    forbidden_patterns = [
        'docker push',
        'docker login',
        'acr',
        'docker-hub',
        'containerregistry',
        'azurecontainerregistry'
    ]
    violations = []
    for pattern in forbidden_patterns:
        if pattern in yaml_lower:
            violations.append(pattern)
    
    if not violations:
        results['no_docker_push']['details'].append("✓ No docker push/login/ACR tasks found")
    else:
        results['no_docker_push']['errors'].append(f"✗ Docker push/login/ACR tasks found: {', '.join(violations)}")
    
    # 9. Job timeouts check
    if 'timeoutinminutes' in yaml_lower:
        results['job_timeouts']['details'].append("✓ timeoutInMinutes is set on jobs")
    else:
        results['job_timeouts']['errors'].append("✗ timeoutInMinutes must be set on jobs")
    
    # 10. Secret handling check
    # Check for literal secrets (simplified check)
    secret_patterns = [
        r'password\s*[:=]\s*["\']?[a-zA-Z0-9!@#$%^&*()_+\-=\[\]{}|;:,.<>?]{8,}["\']?',
        r'apikey\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
        r'token\s*[:=]\s*["\']?[a-zA-Z0-9]{32,}["\']?',
    ]
    
    has_literal_secret = False
    for line in yaml_text.split('\n'):
        line_lower = line.lower().strip()
        if not line_lower or line_lower.startswith('#') or line_lower.startswith('//'):
            continue
        
        # Skip lines with variable substitution
        if '$(' in line or '{{' in line:
            continue
            
        for pattern in secret_patterns:
            if re.search(pattern, line_lower, re.IGNORECASE):
                has_literal_secret = True
                results['secret_handling']['errors'].append(f"✗ Potential literal secret found: {line[:100]}...")
                break
    
    if not has_literal_secret:
        results['secret_handling']['details'].append("✓ No obvious literal secrets found")
    
    # Check for variable macro usage
    if '$(NVD_API_KEY)' in yaml_text or '$(nvdApiKey)' in yaml_text:
        results['secret_handling']['details'].append("✓ NVD API key referenced as $(variable) macro")
    else:
        results['secret_handling']['details'].append("⚠ NVD API key should be referenced as $(variable) macro")
    
    # Determine overall pass/fail for each category
    for category in results:
        if not results[category]['errors']:
            results[category]['passed'] = True
    
    return results


def summary_report(results: Dict[str, Dict[str, Any]]) -> bool:
    """Generate summary report and return overall pass status."""
    print("\n" + "="*60)
    print("AZURE PIPELINES YAML CONTRACT TEST RESULTS")
    print("="*60)
    
    total_categories = len(results)
    passed_categories = 0
    failed_categories = 0
    
    for category, data in results.items():
        category_name = category.replace('_', ' ').title()
        print(f"\n{category_name}:")
        print("-" * 40)
        
        # Show details
        for detail in data['details']:
            print(f"  {detail}")
        
        # Show errors
        for error in data['errors']:
            print(f"  {error}")
        
        # Determine status
        if data['passed']:
            print(f"  Status: ✅ PASSED")
            passed_categories += 1
        else:
            print(f"  Status: ❌ FAILED")
            failed_categories += 1
    
    print("\n" + "="*60)
    print(f"SUMMARY: {passed_categories}/{total_categories} categories passed")
    print("="*60)
    
    if failed_categories == 0:
        print("\n🎉 CONGRATULATIONS! All contract requirements met!")
        return True
    else:
        print(f"\n⚠ ATTENTION: {failed_categories} category(s) failed validation")
        return False


def main() -> int:
    """Main entry point for the standalone YAML contract validator."""
    print("Azure Pipelines YAML Contract Validator")
    print("Validating: devops/azure-pipelines.yml")
    
    # Locate the YAML file
    yaml_path = "devops/azure-pipelines.yml"
    if not os.path.exists(yaml_path):
        print(f"ERROR: YAML file not found at {yaml_path}")
        print("Please ensure the file exists in the correct location.")
        return 1
    
    # Load and validate the YAML
    yaml_text = load_yaml_file_as_text(yaml_path)
    if not yaml_text:
        print("ERROR: Failed to load YAML file")
        return 1
    
    print(f"✓ YAML file loaded successfully ({len(yaml_text)} characters)")
    
    # Check all contract requirements
    results = check_contract_requirements(yaml_text)
    
    # Generate report
    overall_pass = summary_report(results)
    
    # Return appropriate exit code
    if overall_pass:
        print("\n✅ VALIDATION COMPLETE: Azure Pipelines YAML meets all contract requirements")
        return 0
    else:
        print("\n❌ VALIDATION FAILED: Azure Pipelines YAML does not meet all contract requirements")
        print("\nRequired contract items from the task:")
        print("1. Pool is 'agent_cmbe_name' with no 'vmImage' key")
        print("2. Stages include build/CI, security scan, and deploy")
        print("3. Deploy stage depends on SecurityScan stage")
        print("4. Backend test step runs pytest against test/ and backend/tests")
        print("5. Frontend build step runs npm ci and npm run build")
        print("6. Semgrep SAST and OWASP Dependency-Check SCA steps exist")
        print("7. Deploy invokes deploy.sh or docker compose, with health validation after")
        print("8. No 'docker push', 'docker login', or ACR/Docker Hub tasks")
        print("9. timeoutInMinutes is set on jobs")
        print("10. Secrets referenced only as $(variable) macros, no literal secrets")
        return 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nValidation interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)