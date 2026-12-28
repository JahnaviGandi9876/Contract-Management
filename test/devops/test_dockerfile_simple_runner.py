#!/usr/bin/env python3
"""
Simple test runner for Dockerfile contract validation.
This runs without requiring pytest installation.
"""

import sys
import re
import os
from pathlib import Path

# Paths to Dockerfiles
DEV_OPS_DIR = Path("/workspace/devops")
BACKEND_DOCKERFILE = DEV_OPS_DIR / "Dockerfile.backend"
FRONTEND_DOCKERFILE = DEV_OPS_DIR / "Dockerfile.frontend"


def _read_dockerfile(path: Path) -> str:
    """Read Dockerfile content if it exists."""
    if not path.exists():
        return ""
    return path.read_text()


def _count_from_lines(content: str) -> int:
    """Count number of FROM instructions."""
    return len([line for line in content.split('\n') if line.strip().startswith('FROM')])


def _has_pinned_tag(content: str) -> bool:
    """Check if FROM lines use pinned tags (not :latest)."""
    for line in content.split('\n'):
        if line.strip().startswith('FROM'):
            if ':latest' in line.lower():
                return False
            if ':' in line:
                tag_part = line.split(':', 1)[1].strip()
                if not tag_part or tag_part.isspace():
                    return False
                if tag_part.lower().replace('"', '').replace("'", "").strip() == 'latest':
                    return False
    return True


def _contains_pattern(content: str, pattern: str) -> bool:
    """Check if content contains a regex pattern."""
    return bool(re.search(pattern, content, re.IGNORECASE))


def _has_non_root_user(content: str) -> bool:
    """Check if Dockerfile creates and uses a non-root USER."""
    user_lines = [line for line in content.split('\n') 
                  if line.strip().startswith('USER')]
    for line in user_lines:
        user_value = line.split('USER', 1)[1].strip()
        if user_value not in ['root', '0']:
            return True
    return False


def _exposes_port(content: str, port: int) -> bool:
    """Check if Dockerfile exposes specific port."""
    port_str = str(port)
    for line in content.split('\n'):
        if line.strip().startswith('EXPOSE'):
            if port_str in re.findall(r'\d+', line):
                return True
    return False


def main():
    """Run Dockerfile contract tests."""
    print("Running Dockerfile contract validation tests...")
    print("=" * 60)
    
    tests_passed = 0
    tests_total = 0
    
    # Check if Dockerfiles exist
    print(f"1. Checking if Dockerfiles exist...")
    backend_exists = BACKEND_DOCKERFILE.exists()
    frontend_exists = FRONTEND_DOCKERFILE.exists()
    
    if backend_exists:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile exists at {BACKEND_DOCKERFILE}")
    else:
        print(f"   ✗ Backend Dockerfile missing at {BACKEND_DOCKERFILE}")
    tests_total += 1
    
    if frontend_exists:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile exists at {FRONTEND_DOCKERFILE}")
    else:
        print(f"   ✗ Frontend Dockerfile missing at {FRONTEND_DOCKERFILE}")
    tests_total += 1
    
    # Read Dockerfile contents
    backend_content = _read_dockerfile(BACKEND_DOCKERFILE)
    frontend_content = _read_dockerfile(FRONTEND_DOCKERFILE)
    
    # Test 1: Multi-stage builds
    print(f"\n2. Checking for multi-stage builds...")
    backend_from_count = _count_from_lines(backend_content)
    frontend_from_count = _count_from_lines(frontend_content)
    
    if backend_from_count >= 2:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile has {backend_from_count} stages (≥2 required)")
    else:
        print(f"   ✗ Backend Dockerfile has {backend_from_count} stages (≥2 required)")
    tests_total += 1
    
    if frontend_from_count >= 2:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile has {frontend_from_count} stages (≥2 required)")
    else:
        print(f"   ✗ Frontend Dockerfile has {frontend_from_count} stages (≥2 required)")
    tests_total += 1
    
    # Test 2: Pinned tags
    print(f"\n3. Checking for pinned tags (no ':latest')...")
    backend_pinned = _has_pinned_tag(backend_content)
    frontend_pinned = _has_pinned_tag(frontend_content)
    
    if backend_pinned:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile uses pinned tags")
    else:
        print(f"   ✗ Backend Dockerfile uses ':latest' or unpinned tags")
    tests_total += 1
    
    if frontend_pinned:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile uses pinned tags")
    else:
        print(f"   ✗ Frontend Dockerfile uses ':latest' or unpinned tags")
    tests_total += 1
    
    # Test 3: Non-root user
    print(f"\n4. Checking for non-root user...")
    backend_non_root = _has_non_root_user(backend_content)
    
    if backend_non_root:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile uses non-root USER")
    else:
        print(f"   ✗ Backend Dockerfile uses root USER (should use non-root)")
    tests_total += 1
    
    # Test 4: Exposes correct ports
    print(f"\n5. Checking exposed ports...")
    backend_exposes_8000 = _exposes_port(backend_content, 8000)
    frontend_exposes_80 = _exposes_port(frontend_content, 80)
    
    if backend_exposes_8000:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile EXPOSEs port 8000")
    else:
        print(f"   ✗ Backend Dockerfile should EXPOSE port 8000")
    tests_total += 1
    
    if frontend_exposes_80:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile EXPOSEs port 80")
    else:
        print(f"   ✗ Frontend Dockerfile should EXPOSE port 80")
    tests_total += 1
    
    # Test 5: No 'docker push' commands
    print(f"\n6. Checking for 'docker push' commands...")
    backend_no_push = 'docker push' not in backend_content.lower()
    frontend_no_push = 'docker push' not in frontend_content.lower()
    
    if backend_no_push:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile doesn't contain 'docker push'")
    else:
        print(f"   ✗ Backend Dockerfile contains 'docker push' command")
    tests_total += 1
    
    if frontend_no_push:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile doesn't contain 'docker push'")
    else:
        print(f"   ✗ Frontend Dockerfile contains 'docker push' command")
    tests_total += 1
    
    # Test 6: No registry references (ACR, docker.io, etc.)
    print(f"\n7. Checking for registry references...")
    registry_patterns = [r'acr\\.', r'docker\\.io/', r'\\.azurecr\\.io']
    
    backend_no_registry = True
    frontend_no_registry = True
    
    for pattern in registry_patterns:
        if _contains_pattern(backend_content, pattern):
            backend_no_registry = False
            break
    
    for pattern in registry_patterns:
        if _contains_pattern(frontend_content, pattern):
            frontend_no_registry = False
            break
    
    if backend_no_registry:
        tests_passed += 1
        print(f"   ✓ Backend Dockerfile has no ACR/docker.io registry references")
    else:
        print(f"   ✗ Backend Dockerfile contains registry references")
    tests_total += 1
    
    if frontend_no_registry:
        tests_passed += 1
        print(f"   ✓ Frontend Dockerfile has no ACR/docker.io registry references")
    else:
        print(f"   ✗ Frontend Dockerfile contains registry references")
    tests_total += 1
    
    # Summary
    print("\n" + "=" * 60)
    print(f"Test Summary: {tests_passed}/{tests_total} tests passed")
    
    if tests_passed == tests_total:
        print("✓ All Dockerfile contract tests passed!") 
        return 0
    else:
        print(f"✗ {tests_total - tests_passed} test(s) failed") 
        return 1


if __name__ == "__main__":
    sys.exit(main())
