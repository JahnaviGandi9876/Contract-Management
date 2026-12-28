#!/usr/bin/env python3
"""Verify that required dependencies for DevOps contract tests are installed."""

import sys
import subprocess
import os

def check_package(package_name: str, import_name: str = None) -> bool:
    """Check if a Python package is installed."""
    try:
        if import_name is None:
            import_name = package_name
        # Try to import the package
        __import__(import_name)
        print(f"✓ {package_name} is installed")
        return True
    except ImportError as e:
        print(f"✗ {package_name} is NOT installed: {e}")
        return False

def install_dependencies():
    """Install required dependencies from requirements-devops-test.txt."""
    requirements_file = os.path.join(os.path.dirname(__file__), "requirements-devops-test.txt")
    
    if not os.path.exists(requirements_file):
        print(f"Requirements file not found: {requirements_file}")
        return False
    
    print(f"Installing dependencies from {requirements_file}...")
    try:
        # Use pip to install dependencies
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", requirements_file],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0:
            print("✓ Dependencies installed successfully")
            return True
        else:
            print(f"✗ Failed to install dependencies:")
            print(f"STDOUT: {result.stdout}")
            print(f"STDERR: {result.stderr}")
            return False
    except Exception as e:
        print(f"✗ Exception during installation: {e}")
        return False

def main():
    """Check and install required dependencies."""
    print("Checking dependencies for DevOps contract tests...")
    
    # Check key dependencies
    required_packages = [
        ("pytest", "pytest"),
        ("PyYAML", "yaml"),
    ]
    
    all_installed = True
    for package_name, import_name in required_packages:
        if not check_package(package_name, import_name):
            all_installed = False
    
    if not all_installed:
        print("\nSome dependencies are missing. Attempting to install...")
        if install_dependencies():
            # Verify installation
            print("\nVerifying installation after install...")
            all_installed = True
            for package_name, import_name in required_packages:
                if not check_package(package_name, import_name):
                    all_installed = False
    
    if all_installed:
        print("\n✓ All dependencies are installed and ready")
        sys.exit(0)
    else:
        print("\n✗ Some dependencies are still missing")
        sys.exit(1)

if __name__ == "__main__":
    main()