#!/usr/bin/env python3
"""
Test script to verify that test/requirements-devops-test.txt installs correctly.
This script creates a temporary virtual environment, installs the dependencies,
and verifies the installed packages.
"""

import subprocess
import os
import sys
import tempfile

def test_install():
    """Test installation of test requirements in a clean environment."""
    
    # Create a temporary directory for the virtual environment
    with tempfile.TemporaryDirectory() as tmpdir:
        venv_dir = os.path.join(tmpdir, 'test_env')
        
        print(f"Creating virtual environment at {venv_dir}")
        
        # Create virtual environment
        result = subprocess.run(
            [sys.executable, '-m', 'venv', venv_dir],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode != 0:
            print(f"Failed to create virtual environment: {result.stderr}")
            return False
        
        # Determine pip executable path
        if os.name == 'nt':  # Windows
            pip_path = os.path.join(venv_dir, 'Scripts', 'pip.exe')
        else:  # Linux/Mac
            pip_path = os.path.join(venv_dir, 'bin', 'pip')
        
        # Install requirements
        requirements_path = '/workspace/test/requirements-devops-test.txt'
        print(f"Installing requirements from {requirements_path}")
        
        result = subprocess.run(
            [pip_path, 'install', '-r', requirements_path],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode != 0:
            print(f"Failed to install requirements: {result.stderr}")
            return False
        
        print("Requirements installed successfully!")
        
        # List installed packages to verify
        result = subprocess.run(
            [pip_path, 'list'],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0:
            print("\nInstalled packages:")
            print(result.stdout)
            
            # Check for required packages
            installed = result.stdout.lower()
            if 'pytest' in installed and 'pyyaml' in installed and 'httpx' in installed:
                print("\n✓ All required packages (pytest, PyYAML, httpx) are installed!")
                return True
            else:
                print("\n✗ Missing required packages!")
                return False
        else:
            print(f"Failed to list packages: {result.stderr}")
            return False

if __name__ == '__main__':
    success = test_install()
    sys.exit(0 if success else 1)