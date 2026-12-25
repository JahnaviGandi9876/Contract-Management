#!/usr/bin/env python3
"""Install dependencies and run Azure Pipelines YAML contract tests.

This script handles the complete workflow for running DevOps contract tests:
1. Checks Python environment
2. Installs required dependencies
3. Runs the test suite
4. Reports results
"""

import os
import sys
import subprocess
import traceback
from typing import Tuple, List


def run_command(cmd: List[str], check: bool = True) -> Tuple[int, str, str]:
    """Run a shell command and return (exit_code, stdout, stderr)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=check
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.CalledProcessError as e:
        return e.returncode, e.stdout, e.stderr
    except Exception as e:
        return 1, "", f"Failed to run command {cmd}: {e}"


def check_python_version() -> bool:
    """Check if Python version is compatible."""
    major, minor = sys.version_info[:2]
    print(f"Python version: {major}.{minor}.{sys.version_info[2]}")
    return major >= 3 and minor >= 7


def check_pip_available() -> bool:
    """Check if pip is available."""
    try:
        exit_code, stdout, stderr = run_command([sys.executable, "-m", "pip", "--version"], check=False)
        if exit_code == 0:
            print(f"pip available: {stdout.strip()}")
            return True
        else:
            print(f"pip not available: {stderr.strip()}")
            return False
    except Exception:
        return False


def install_requirements() -> bool:
    """Install required dependencies."""
    requirements_files = [
        "test/requirements-devops-test.txt",
        "backend/requirements.txt"
    ]
    
    success = True
    
    for req_file in requirements_files:
        if os.path.exists(req_file):
            print(f"\nInstalling dependencies from {req_file}...")
            cmd = [sys.executable, "-m", "pip", "install", "-r", req_file]
            
            print(f"Running: {' '.join(cmd)}")
            exit_code, stdout, stderr = run_command(cmd, check=False)
            
            if exit_code == 0:
                print(f"Successfully installed dependencies from {req_file}")
                if stdout.strip():
                    print(f"Output: {stdout[:500]}...")
            else:
                print(f"Failed to install dependencies from {req_file}")
                print(f"Exit code: {exit_code}")
                print(f"Stderr: {stderr[:500]}...")
                success = False
                
                # Try alternative installation method
                print(f"\nTrying alternative installation method...")
                cmd = [sys.executable, "-m", "pip", "install", 
                       "pytest>=8.3.0", "PyYAML>=6.0.0", "httpx>=0.27.0"]
                exit_code, stdout, stderr = run_command(cmd, check=False)
                if exit_code == 0:
                    print("Alternative installation successful")
                    success = True
                else:
                    print(f"Alternative installation also failed: {stderr[:500]}...")
        else:
            print(f"Requirements file {req_file} not found")
    
    return success


def check_dependencies() -> bool:
    """Check if required dependencies are installed."""
    test_modules = ["pytest", "yaml", "httpx"]
    all_available = True
    
    for module in test_modules:
        try:
            if module == "yaml":
                import yaml
            else:
                __import__(module)
            print(f"✓ {module} is available")
        except ImportError:
            print(f"✗ {module} is NOT available")
            all_available = False
    
    return all_available


def run_tests() -> Tuple[int, str, str]:
    """Run the Azure Pipelines YAML contract tests."""
    test_files = [
        "test/devops/test_pipeline_contract_fixed.py",
        "test/devops/test_imports.py"
    ]
    
    # Check which test files exist
    existing_test_files = []
    for test_file in test_files:
        if os.path.exists(test_file):
            existing_test_files.append(test_file)
        else:
            print(f"Test file {test_file} not found")
    
    if not existing_test_files:
        return 1, "", "No test files found"
    
    print(f"\nRunning tests from {existing_test_files[0]}...")
    cmd = [sys.executable, "-m", "pytest", existing_test_files[0], "-v", "--tb=short"]
    
    print(f"Running: {' '.join(cmd)}")
    exit_code, stdout, stderr = run_command(cmd, check=False)
    
    return exit_code, stdout, stderr


def main() -> int:
    """Main entry point."""
    print("=" * 60)
    print("Azure Pipelines YAML Contract Test Runner")
    print("=" * 60)
    
    # Step 1: Check environment
    print("\n1. Checking environment...")
    if not check_python_version():
        print("ERROR: Python 3.7+ required")
        return 1
    
    if not check_pip_available():
        print("ERROR: pip not available")
        return 1
    
    # Step 2: Check dependencies
    print("\n2. Checking dependencies...")
    if check_dependencies():
        print("\nAll dependencies already installed")
    else:
        print("\nSome dependencies missing, attempting installation...")
        if not install_requirements():
            print("\nERROR: Failed to install dependencies")
            print("Please install manually:")
            print("  pip install pytest>=8.3.0 PyYAML>=6.0.0 httpx>=0.27.0")
            return 1
        
        # Verify installation
        if not check_dependencies():
            print("\nERROR: Still missing dependencies after installation")
            return 1
    
    # Step 3: Run tests
    print("\n3. Running tests...")
    exit_code, stdout, stderr = run_tests()
    
    # Step 4: Report results
    print("\n4. Test Results:")
    print("=" * 40)
    
    result_text = "PASSED" if exit_code == 0 else "FAILED"
    print(f"Exit Code: {exit_code} ({result_text})")
    
    if stdout:
        print("\nStandard Output:")
        print(stdout[-1000:])  # Last 1000 characters (most relevant)
    
    if stderr:
        print("\nStandard Error:")
        print(stderr[-1000:])  # Last 1000 characters
    
    print("=" * 40)
    
    if exit_code == 0:
        print("\n🎉 All tests passed successfully!")
    else:
        print("\n❌ Some tests failed")
    
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nTest run interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        traceback.print_exc()
        sys.exit(1)
