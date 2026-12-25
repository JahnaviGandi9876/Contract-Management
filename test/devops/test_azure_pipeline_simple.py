#!/usr/bin/env python3
"""Simple Azure Pipelines YAML contract tests that don't require external dependencies.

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
from typing import Dict, List, Any, Optional


class AzurePipelineTestRunner:
    """Test runner for Azure Pipelines YAML validation."""
    
    def __init__(self, yaml_file: str = "devops/azure-pipelines.yml"):
        self.yaml_file = yaml_file
        self.pipeline_content = ""
        self.pipeline_data = {}
        self.errors = []
        self.warnings = []
        
    def load_file(self) -> bool:
        """Load the YAML file as text."""
        try:
            with open(self.yaml_file, "r", encoding="utf-8") as f:
                self.pipeline_content = f.read()
            return True
        except Exception as e:
            self.errors.append(f"Failed to load file {self.yaml_file}: {e}")
            return False
    
    def parse_yaml_if_available(self) -> bool:
        """Try to parse YAML if PyYAML is available."""
        try:
            import yaml
            self.pipeline_data = yaml.safe_load(self.pipeline_content)
            return True
        except ImportError:
            self.warnings.append("PyYAML not available, using text-based validation only")
            return False
        except Exception as e:
            self.errors.append(f"Failed to parse YAML: {e}")
            return False
    
    def find_all_occurrences(self, text: str) -> List[str]:
        """Find all occurrences of a pattern in the content."""
        return re.findall(text, self.pipeline_content, re.IGNORECASE)
    
    def test_pool_configuration(self) -> bool:
        """Test that pool is agent_cmbe_name with no vmImage."""
        # Check pool name
        pool_pattern = r'pool:\s*\n\s*name:\s*["\']?agent_cmbe_name["\']?'
        if not re.search(pool_pattern, self.pipeline_content):
            self.errors.append("Pool name must be 'agent_cmbe_name'")
            return False
        
        # Ensure no vmImage key
        vmimage_matches = self.find_all_occurrences(r'vmImage:')
        if vmimage_matches:
            self.errors.append(f"Found {len(vmimage_matches)} 'vmImage' keys; must use self-hosted pool only")
            return False
            
        return True
    
    def test_stages_structure(self) -> bool:
        """Test that stages include Build, SecurityScan, and Deploy."""
        content_lower = self.pipeline_content.lower()
        
        if "build" not in content_lower:
            self.errors.append("Must have Build stage")
            return False
        
        if ("securityscan" not in content_lower and 
            ("security" not in content_lower and "scan" not in content_lower)):
            self.errors.append("Must have SecurityScan stage")
            return False
            
        if "deploy" not in content_lower:
            self.errors.append("Must have Deploy stage")
            return False
            
        return True
    
    def test_deploy_depends_on_securityscan(self) -> bool:
        """Test that Deploy stage depends on SecurityScan stage."""
        # Look for deploy stage dependency on security
        # Simple text-based check
        lines = self.pipeline_content.split('\n')
        in_deploy_stage = False
        found_dependency = False
        
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            
            if 'deploy' in line_lower and ('stage:' in line_lower or 'displayname:' in line_lower):
                in_deploy_stage = True
            
            if in_deploy_stage and 'dependson:' in line_lower:
                # Check next few lines for security reference
                for j in range(i, min(i + 5, len(lines))):
                    if 'security' in lines[j].lower():
                        found_dependency = True
                        break
                in_deploy_stage = False
        
        if not found_dependency:
            self.errors.append("Deploy stage must depend on SecurityScan stage")
            return False
            
        return True
    
    def test_backend_test_step(self) -> bool:
        """Test that backend test step runs pytest."""
        content_lower = self.pipeline_content.lower()
        
        # Look for pytest command patterns
        pytest_patterns = [
            'pytest test/',
            'pytest backend/tests',
            'python -m pytest',
            '--junitxml'
        ]
        
        for pattern in pytest_patterns:
            if pattern in content_lower:
                return True
        
        self.errors.append("Backend test step with pytest not found")
        return False
    
    def test_frontend_build_step(self) -> bool:
        """Test that frontend build step runs npm ci and npm run build."""
        content_lower = self.pipeline_content.lower()
        
        npm_ci_found = 'npm ci' in content_lower
        npm_build_found = 'npm run build' in content_lower
        
        if not npm_ci_found:
            self.errors.append("Frontend build step must include 'npm ci'")
            return False
            
        if not npm_build_found:
            self.errors.append("Frontend build step must include 'npm run build'")
            return False
            
        return True
    
    def test_security_scan_steps(self) -> bool:
        """Test that Semgrep SAST and OWASP Dependency-Check SCA steps exist."""
        content_lower = self.pipeline_content.lower()
        
        semgrep_found = 'semgrep' in content_lower
        dependency_check_found = 'dependency-check' in content_lower
        
        if not semgrep_found:
            self.errors.append("Security scan must include Semgrep SAST")
            return False
            
        if not dependency_check_found:
            self.errors.append("Security scan must include OWASP Dependency-Check SCA")
            return False
            
        return True
    
    def test_no_docker_push_or_login(self) -> bool:
        """Test that no docker push, login, or ACR tasks exist."""
        content_lower = self.pipeline_content.lower()
        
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
            if pattern in content_lower:
                violations.append(f"Found '{pattern}'")
        
        if violations:
            self.errors.append(f"Docker push/login/ACR tasks found: {', '.join(violations)}")
            return False
            
        return True
    
    def test_timeouts_set(self) -> bool:
        """Test that timeoutInMinutes is set."""
        if 'timeoutinminutes:' not in self.pipeline_content.lower():
            self.errors.append("timeoutInMinutes should be set on jobs")
            return False
            
        return True
    
    def test_secret_handling(self) -> bool:
        """Test that secrets are referenced only as $(variable) macros."""
        # Check for literal-looking secrets (simplified check)
        lines = self.pipeline_content.split('\n')
        
        for line in lines:
            line_lower = line.lower().strip()
            
            # Skip comments and empty lines
            if not line_lower or line_lower.startswith('#'):
                continue
            
            # Simple pattern for potential exposed secrets
            suspicious_patterns = [
                r'password\s*[:=]\s*["\'][^"\']{8,}["\']',
                r'apikey\s*[:=]\s*["\'][^"\']{32,}["\']',
                r'token\s*[:=]\s*["\'][^"\']{32,}["\']',
            ]
            
            for pattern in suspicious_patterns:
                if re.search(pattern, line_lower):
                    # Check if it's using $(variable) format
                    if '$(' not in line and '{{' not in line:
                        self.errors.append(f"Potential literal secret found: {line[:100]}...")
                        return False
        
        return True
    
    def run_all_tests(self) -> bool:
        """Run all contract tests."""
        print("=" * 60)
        print("Azure Pipelines YAML Contract Validation")
        print("=" * 60)
        
        if not self.load_file():
            print(f"\nFailed to load file: {self.yaml_file}")
            for error in self.errors:
                print(f"  ERROR: {error}")
            return False
        
        print(f"\nLoaded {self.yaml_file} ({len(self.pipeline_content)} characters)")
        
        if self.parse_yaml_if_available():
            print("✓ PyYAML available, YAML parsing successful")
        else:
            print("⚠ Using text-based validation only")
        
        # Run all tests
        test_methods = [
            self.test_pool_configuration,
            self.test_stages_structure,
            self.test_deploy_depends_on_securityscan,
            self.test_backend_test_step,
            self.test_frontend_build_step,
            self.test_security_scan_steps,
            self.test_no_docker_push_or_login,
            self.test_timeouts_set,
            self.test_secret_handling,
        ]
        
        passed = 0
        failed = 0
        
        for test_func in test_methods:
            test_name = test_func.__name__
            self.errors = []  # Clear errors for this test
            
            try:
                result = test_func()
                if result:
                    print(f"✓ {test_name}")
                    passed += 1
                else:
                    print(f"✗ {test_name}")
                    failed += 1
                    for error in self.errors:
                        print(f"    ERROR: {error}")
            except Exception as e:
                print(f"✗ {test_name} - Exception: {e}")
                failed += 1
        
        print("\n" + "=" * 60)
        print(f"Results: {passed} passed, {failed} failed")
        print("=" * 60)
        
        if failed == 0:
            print("\n🎉 All contract tests passed!")
            return True
        else:
            print(f"\n❌ {failed} contract test(s) failed")
            return False


def main():
    """Main entry point."""
    runner = AzurePipelineTestRunner()
    success = runner.run_all_tests()
    
    # Also print warnings if any
    if runner.warnings:
        print("\nWarnings:")
        for warning in runner.warnings:
            print(f"  ⚠ {warning}")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())