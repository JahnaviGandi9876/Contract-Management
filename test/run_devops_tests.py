#!/usr/bin/env python3
"""DevOps contract tests runner.

This script ensures all required dependencies are installed before running
the DevOps contract tests. It handles the 'No module named pytest' error
by checking for and installing missing dependencies.
"""

import subprocess
import sys
import os
from pathlib import Path


def check_dependency(package_name: str) -> bool:
    """Check if a Python package is installed."""
    try:
        # Try to import the package
        __import__(package_name.replace('-', '_'))
        return True
    except ImportError:
        return False


def install_requirements() -> bool:
    """Install requirements from test/requirements-devops-test.txt."""
    requirements_file = Path("test/requirements-devops-test.txt")
    if not requirements_file.exists():
        print(f"⚠️ Requirements file not found: {requirements_file}")
        return False
    
    try:
        print("📦 Installing DevOps test dependencies...")
        result = subprocess.run(
            [
                sys.executable, 
                "-m", 
                "pip", 
                "install", 
                "--quiet", 
                "-r", 
                str(requirements_file)
            ],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0:
            print("✅ DevOps test dependencies installed successfully.")
            return True
        else:
            print(f"❌ Failed to install dependencies:\n{result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Error installing dependencies: {e}")
        return False


def run_pytest(test_path: str = "test/devops/") -> bool:
    """Run pytest on the specified test path."""
    try:
        print(f"🚀 Running DevOps contract tests from {test_path}...")
        result = subprocess.run(
            [
                sys.executable, 
                "-m", 
                "pytest", 
                test_path,
                "-v",
                "--tb=short"
            ],
            capture_output=True,
            text=True,
            check=False
        )
        
        print("\n" + "="*80)
        print("TEST EXECUTION RESULTS:")
        print("="*80)
        print(result.stdout)
        if result.stderr:
            print(f"\nSTDERR:\n{result.stderr}")
        
        if result.returncode == 0:
            print("✅ All tests passed!")
            return True
        else:
            print(f"❌ Tests failed with exit code: {result.returncode}")
            return False
    except Exception as e:
        print(f"❌ Error running pytest: {e}")
        return False


def main() -> None:
    """Main entry point."""
    print("🔧 DevOps Contract Tests Runner")
    print("="*80)
    
    # Check for required dependencies
    required_deps = ["pytest", "yaml"]  # PyYAML is imported as 'yaml'
    missing_deps = []
    
    for dep in required_deps:
        if not check_dependency(dep):
            missing_deps.append(dep)
    
    if missing_deps:
        print(f"⚠️ Missing dependencies: {missing_deps}")
        if not install_requirements():
            print("❌ Failed to install missing dependencies. Exiting.")
            sys.exit(1)
    else:
        print("✅ All required dependencies are available.")
    
    # Run the DevOps contract tests
    success = run_pytest()
    
    if success:
        print("\n✅ DevOps contract tests completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ DevOps contract tests failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
