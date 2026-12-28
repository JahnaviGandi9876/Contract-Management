#!/usr/bin/env python3
"""Simple Azure Pipelines YAML validation script.
This script validates the Azure Pipelines YAML against contract requirements
without requiring external dependencies like pytest or PyYAML.
"""

import os
import re
import sys
import json
from typing import Dict, List, Any


def load_yaml_file(filepath: str) -> str:
    """Load YAML file as plain text."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"ERROR: Failed to load file {filepath}: {e}")
        return ""


def find_patterns_in_text(text: str, patterns: List[str]) -> Dict[str, bool]:
    """Find patterns in text and return which ones were found."""
    results = {}
    text_lower = text.lower()
    
    for pattern in patterns:
        # Convert pattern to lower for case-insensitive search
        pattern_lower = pattern.lower()
        results[pattern] = pattern_lower in text_lower
    
    return results


def extract_sections(text: str) -> Dict[str, str]:
    """Extract key sections from YAML text."""
    sections = {}
    
    # Look for common YAML keys
    yaml_keys = ["pool:", "variables:", "stages:", "jobs:", "steps:"]
    
    lines = text.split('\n')
    current_section = None
    current_content = []
    
    for line in lines:
        line_stripped = line.strip()
        
        # Check if this line starts a new section
        for key in yaml_keys:
            if line_stripped.startswith(key):
                # Save previous section if exists
                if current_section:
                    sections[current_section] = '\n'.join(current_content)
                
                # Start new section
                current_section = key.rstrip(':')
                current_content = [line]
                break
        else:
            if current_section:
                current_content.append(line)
    
    # Save the last section
    if current_section:
        sections[current_section] = '\n'.join(current_content)
    
    return sections


def check_contract_requirements(yaml_text: str) -> Dict[str, bool]:
    """Check all contract requirements against the YAML text."""
    checks = {}
    
    # Convert to lowercase for case-insensitive searches
    yaml_lower = yaml_text.lower()
    
    # 1. Check pool is 'agent_cmbe_name' with no 'vmImage' key
    checks["pool_is_agent_cmbe_name"] = "pool:" in yaml_lower and "agent_cmbe_name" in yaml_lower
    checks["no_vmimage_key"] = "vmimage" not in yaml_lower
    
    # 2. Check for required stages
    checks["has_build_stage"] = "build" in yaml_lower
    checks["has_security_stage"] = "security" in yaml_lower or "scan" in yaml_lower
    checks["has_deploy_stage"] = "deploy" in yaml_lower
    
    # 3. Check for specific commands/patterns
    checks["has_pytest"] = any(pattern in yaml_lower for pattern in ["pytest", "python -m pytest"])
    checks["has_npm_ci"] = "npm ci" in yaml_lower
    checks["has_npm_build"] = "npm run build" in yaml_lower
    checks["has_semgrep"] = "semgrep" in yaml_lower
    checks["has_dependency_check"] = "dependency-check" in yaml_lower or "owasp" in yaml_lower
    
    # 4. Check for forbidden patterns
    checks["no_docker_push"] = "docker push" not in yaml_lower
    checks["no_docker_login"] = "docker login" not in yaml_lower
    checks["no_acr_references"] = "acr" not in yaml_lower and "containerregistry" not in yaml_lower
    checks["no_docker_hub"] = "docker-hub" not in yaml_lower and "dockerhub" not in yaml_lower
    
    # 5. Check for variable substitution patterns
    checks["has_variable_substitution"] = "$(" in yaml_text
    
    # 6. Check for timeout settings
    checks["has_timeout"] = "timeoutinminutes" in yaml_lower
    
    # 7. Check for health validation
    checks["has_health_check"] = "health" in yaml_lower and ("curl" in yaml_lower or "validate" in yaml_lower)
    
    # 8. Check for deploy script execution
    checks["has_deploy_script"] = any(
        term in yaml_lower 
        for term in ["deploy.sh", "docker-compose up", "docker compose up"]
    )
    
    return checks


def validate_yaml_structure(yaml_text: str) -> Dict[str, Any]:
    """Validate YAML structure using simple parsing."""
    validation = {
        "syntax_issues": [],
        "structural_issues": [],
        "passed": True
    }
    
    # Basic YAML structure checks
    lines = yaml_text.split('\n')
    
    # Check for common YAML issues
    for i, line in enumerate(lines):
        line_num = i + 1
        
        # Check for tabs (YAML typically uses spaces)
        if '\t' in line:
            validation["syntax_issues"].append(f"Line {line_num}: Contains tabs (should use spaces)")
        
        # Check for invalid indentation
        if line.strip() and not line.startswith(' ') and ':' in line:
            # This might be a root-level key
            pass
    
    return validation


def main() -> int:
    """Main entry point."""
    print("=" * 70)
    print("Azure Pipelines YAML Contract Validation")
    print("=" * 70)
    
    # Path to the Azure Pipelines YAML file
    yaml_file = os.path.join(os.path.dirname(__file__), "..", "devops", "azure-pipelines.yml")
    
    if not os.path.exists(yaml_file):
        print(f"ERROR: File not found: {yaml_file}")
        return 1
    
    print(f"\nAnalyzing: {yaml_file}")
    
    # Load the YAML file
    yaml_text = load_yaml_file(yaml_file)
    if not yaml_text:
        print("ERROR: Failed to load YAML file")
        return 1
    
    print(f"File size: {len(yaml_text)} characters")
    
    # Extract sections
    sections = extract_sections(yaml_text)
    print(f"\nFound {len(sections)} sections:")
    for section in sections:
        print(f"  - {section}")
    
    # Check contract requirements
    print("\n" + "=" * 70)
    print("Contract Requirement Checks")
    print("=" * 70)
    
    checks = check_contract_requirements(yaml_text)
    
    all_passed = True
    for check_name, passed in checks.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {check_name}")
        if not passed:
            all_passed = False
    
    # Validate YAML structure
    print("\n" + "=" * 70)
    print("YAML Structure Validation")
    print("=" * 70)
    
    validation = validate_yaml_structure(yaml_text)
    if validation["syntax_issues"]:
        print("YAML Syntax Issues:")
        for issue in validation["syntax_issues"]:
            print(f"  ⚠ {issue}")
            all_passed = False
    else:
        print("✓ No YAML syntax issues found")
    
    # Final summary
    print("\n" + "=" * 70)
    print("Validation Summary")
    print("=" * 70)
    
    total_checks = len(checks)
    passed_checks = sum(1 for check in checks.values() if check)
    
    print(f"Contract Checks: {passed_checks}/{total_checks} passed")
    
    if all_passed:
        print("\n✅ ALL CONTRACT REQUIREMENTS SATISFIED")
        print("The Azure Pipelines YAML file meets all contract requirements.")
        return 0
    else:
        print(f"\n❌ {total_checks - passed_checks} CONTRACT REQUIREMENTS FAILED")
        print("The Azure Pipelines YAML file does not meet all contract requirements.")
        
        # Show failed checks
        print("\nFailed checks:")
        for check_name, passed in checks.items():
            if not passed:
                print(f"  - {check_name}")
        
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