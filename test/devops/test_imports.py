#!/usr/bin/env python3
"""Simple import test to verify PyYAML can be imported."""

import sys


def test_pyyaml_import() -> None:
    """Test that PyYAML can be imported."""
    try:
        import yaml
        print("✅ PyYAML imported successfully")
    except ImportError as e:
        print(f"❌ Failed to import PyYAML: {e}")
        sys.exit(1)


def test_pytest_import() -> None:
    """Test that pytest can be imported."""
    try:
        import pytest
        print("✅ pytest imported successfully")
    except ImportError as e:
        print(f"❌ Failed to import pytest: {e}")
        sys.exit(1)


if __name__ == "__main__":
    test_pyyaml_import()
    test_pytest_import()
    print("✅ All imports verified")
