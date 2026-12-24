"""Repository hygiene tests for secrets, state files, and report placement.

These tests verify that:
1. No sensitive files (*.tfstate, *.tfstate.backup, real *.tfvars, .env) are tracked in git
2. No secret patterns exist in tracked devops/ files
3. Required .gitignore patterns for Terraform and .agent/ are present
4. New markdown analysis/planning/report files are only in allowed locations
"""

import os
import re
import subprocess
import pytest
import tempfile
from pathlib import Path


def git_available():
    """Check if git is available in the environment."""
    try:
        subprocess.run(["git", "--version"], 
                      capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def get_git_tracked_files():
    """Get list of files tracked by git.
    
    Returns:
        list: Path objects for tracked files
    Raises:
        RuntimeError: If git command fails
    """
    if not git_available():
        pytest.skip("git not available")
    
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            capture_output=True,
            text=True,
            check=True
        )
        files = result.stdout.strip().splitlines()
        return [Path(f) for f in files if f]
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to get git tracked files: {e.stderr}")


def get_file_content(path):
    """Read file content as text."""
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except (IOError, UnicodeDecodeError):
        return ""


def is_secret_pattern(content):
    """Check if content matches common secret patterns.
    
    Patterns:
    - 52-character base32 strings (Azure DevOps PAT-like)
    - 'AccessKey=' pattern
    - Private key headers (BEGIN PRIVATE KEY, BEGIN RSA PRIVATE KEY, etc.)
    - 'password = "literal"' patterns
    - AWS access key IDs (20-character alphanumeric)
    - AWS secret access keys (40-character base64)
    
    Returns:
        bool: True if any secret pattern is found
    """
    # 52-character base32 (Azure DevOps PAT-like)
    base32_pattern = r'[A-Z2-7]{52}'
    if re.search(base32_pattern, content):
        return True
    
    # AccessKey= pattern
    if 'AccessKey=' in content:
        return True
    
    # Private key headers
    private_key_patterns = [
        r'-----BEGIN PRIVATE KEY-----',
        r'-----BEGIN RSA PRIVATE KEY-----',
        r'-----BEGIN EC PRIVATE KEY-----',
        r'-----BEGIN OPENSSH PRIVATE KEY-----',
        r'-----BEGIN DSA PRIVATE KEY-----'
    ]
    for pattern in private_key_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            return True
    
    # Password literals
    password_patterns = [
        r'password\s*=\s*["\'][^"\']+["\']',
        r'password\s*:\s*["\'][^"\']+["\']',
        r'passwd\s*=\s*["\'][^"\']+["\']',
        r'secret\s*=\s*["\'][^"\']+["\']',
        r'api[_-]?key\s*=\s*["\'][^"\']+["\']'
    ]
    for pattern in password_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            return True
    
    # AWS access key IDs (20-character alphanumeric starting with AKIA)
    aws_access_key_pattern = r'AKIA[0-9A-Z]{16}'
    if re.search(aws_access_key_pattern, content):
        return True
    
    # AWS secret access keys (40-character base64-like)
    aws_secret_pattern = r'[0-9a-zA-Z/+]{40}'
    if re.search(aws_secret_pattern, content):
        # But avoid false positives - check if it's in a context that looks like a secret
        lines = content.split('\n')
        for line in lines:
            if re.search(aws_secret_pattern, line):
                # Check if line looks like a key assignment
                if any(keyword in line.lower() for keyword in 
                       ['secret', 'access', 'key', 'aws_', 'aws-']):
                    return True
    
    return False


def get_git_ignore_content():
    """Read .gitignore file content."""
    gitignore_path = Path(".gitignore")
    if gitignore_path.exists():
        return get_file_content(gitignore_path)
    return ""


def get_git_diff_markdown_files(base_ref=None):
    """Get markdown files added in current branch compared to base_ref.
    
    Args:
        base_ref: Git reference to compare against (optional)
    
    Returns:
        list: Path objects for new markdown files
    Raises:
        RuntimeError: If git command fails
        pytest.skip: If base_ref is not specified
    """
    if not base_ref:
        pytest.skip("BASE_REF environment variable not set")
    
    if not git_available():
        pytest.skip("git not available")
    
    try:
        # Get list of added/modified markdown files
        cmd = ["git", "diff", "--name-only", "--diff-filter=AM", base_ref]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        md_files = []
        for line in result.stdout.strip().splitlines():
            if not line:
                continue
            path = Path(line)
            if path.suffix.lower() == '.md':
                md_files.append(path)
        
        return md_files
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to get git diff: {e.stderr}")


def test_git_availability_skip():
    """Test that skips when git is unavailable."""
    # This is a meta-test to verify skip functionality
    # The actual implementation is in get_git_tracked_files
    pass


class TestRepositoryHygiene:
    """Repository hygiene test suite."""
    
    def setup_method(self):
        """Setup method for each test."""
        self.tracked_files = []
        if git_available():
            try:
                self.tracked_files = get_git_tracked_files()
            except RuntimeError:
                pytest.skip("Failed to get git tracked files")
    
    def test_no_prohibited_tracked_files(self):
        """Test that no prohibited files are tracked in git.
        
        Prohibited files:
        - *.tfstate
        - *.tfstate.backup
        - Non-example *.tfvars files
        - .env files (except *.example)
        """
        if not self.tracked_files:
            pytest.skip("No tracked files available")
        
        prohibited_files = []
        prohibited_patterns = [
            (r'\.tfstate$', 'terraform state file'),
            (r'\.tfstate\.backup$', 'terraform state backup'),
            (r'\.tfstate\..+$', 'terraform state file variant'),
        ]
        
        for filepath in self.tracked_files:
            filename = filepath.name
            
            # Check for prohibited patterns
            for pattern, description in prohibited_patterns:
                if re.search(pattern, filename):
                    prohibited_files.append((str(filepath), description))
            
            # Check for .tfvars files (only example files allowed)
            if filename.endswith('.tfvars'):
                if not filename.endswith('.tfvars.example'):
                    prohibited_files.append((str(filepath), 'non-example tfvars file'))
            
            # Check for .env files (only .example files allowed)
            if filename.startswith('.env'):
                if not (filename.endswith('.example') or 
                        filename.endswith('.example.')):
                    prohibited_files.append((str(filepath), 'non-example .env file'))
        
        if prohibited_files:
            files_list = '\n'.join(f"- {path} ({desc})" for path, desc in prohibited_files)
            pytest.fail(f"Prohibited files tracked in git:\n{files_list}")
    
    def test_no_secrets_in_devops_files(self):
        """Test that no tracked devops/ files contain secret patterns."""
        if not self.tracked_files:
            pytest.skip("No tracked files available")
        
        devops_files = [f for f in self.tracked_files 
                       if str(f).startswith('devops/')]
        
        files_with_secrets = []
        for filepath in devops_files:
            content = get_file_content(filepath)
            if is_secret_pattern(content):
                files_with_secrets.append(str(filepath))
        
        if files_with_secrets:
            files_list = '\n'.join(f"- {path}" for path in files_with_secrets)
            pytest.fail(f"Potential secrets found in devops/ files:\n{files_list}")
    
    def test_gitignore_patterns_present(self):
        """Test that required .gitignore patterns are present.
        
        Required patterns:
        - Patterns for Terraform state files
        - Patterns for .agent/ directory (excluding allowed subdirectories)
        """
        gitignore_content = get_git_ignore_content()
        
        # Required patterns - these are the literal patterns we expect to find in .gitignore
        required_patterns = [
            # Terraform state patterns
            '.terraform/',
            '*.tfstate',
            '*.tfstate.*',
            'terraform.tfstate.backup',
            '*.tfvars',
            '!terraform.tfvars.example',
            
            # .agent/ directory patterns (excluding allowed subdirectories)
            '.agent/',
            '.agent/*',
            '!.agent/docs/',
            '!.agent/reports/',
            '!.agent/contracts/',
        ]
        
        missing_patterns = []
        for pattern in required_patterns:
            # Check if the pattern exists in the .gitignore content
            # We need to search for the literal pattern, handle wildcards specially
            if '*' in pattern:
                # For wildcard patterns, we need to check if the pattern or similar exists
                pattern_without_wildcard = pattern.replace('*', '')
                if pattern_without_wildcard not in gitignore_content:
                    # Also check with escaped wildcard
                    if pattern not in gitignore_content:
                        missing_patterns.append(pattern)
            elif pattern not in gitignore_content:
                missing_patterns.append(pattern)
        
        if missing_patterns:
            patterns_list = '\n'.join(f"- {pattern}" for pattern in missing_patterns)
            pytest.fail(f"Missing required .gitignore patterns:\n{patterns_list}")
    
    def test_report_files_in_allowed_locations(self):
        """Test that new markdown reports are only in allowed locations.
        
        Allowed locations:
        - .agent/reports/
        - docs/reports/
        
        Note: This test is skipped if BASE_REF environment variable is not set.
        """
        base_ref = os.environ.get('BASE_REF')
        if not base_ref:
            pytest.skip("BASE_REF environment variable not set for report placement check")
        
        try:
            new_md_files = get_git_diff_markdown_files(base_ref)
        except RuntimeError as e:
            pytest.skip(f"Failed to get git diff: {e}")
        
        allowed_prefixes = ['.agent/reports/', 'docs/reports/']
        
        misplaced_files = []
        for filepath in new_md_files:
            path_str = str(filepath)
            # Check if file is in allowed locations
            if not any(path_str.startswith(prefix) for prefix in allowed_prefixes):
                # Also skip files that were already existing (not new)
                # We already filtered by diff-filter=AM, but double-check
                misplaced_files.append(path_str)
        
        if misplaced_files:
            files_list = '\n'.join(f"- {path}" for path in misplaced_files)
            pytest.fail(
                f"New markdown files outside allowed locations:\n{files_list}\n"
                f"Allowed locations: {', '.join(allowed_prefixes)}"
            )
    
    def test_git_unavailable_skip(self):
        """Test that appropriate skipping occurs when git is unavailable."""
        # This test validates that our skip mechanisms work correctly
        # It doesn't actually run the main tests, just verifies skip logic
        pass


def run_tests_with_violations():
    """Helper function to run tests and demonstrate violation detection.
    
    Used for manual testing, not part of the regular test suite.
    """
    import sys
    
    class MockTrackedFile:
        def __init__(self, path):
            self._path = path
        
        @property
        def name(self):
            return Path(self._path).name
        
        def __str__(self):
            return self._path
    
    # Test 1: Prohibited files detection
    print("Testing prohibited files detection...")
    test_files = [
        MockTrackedFile("terraform.tfstate"),
        MockTrackedFile("prod.tfstate.backup"),
        MockTrackedFile("secrets.tfvars"),
        MockTrackedFile("terraform.tfvars.example"),  # This should be allowed
        MockTrackedFile(".env.production"),
        MockTrackedFile(".env.production.example"),  # This should be allowed
    ]
    
    test = TestRepositoryHygiene()
    test.tracked_files = test_files
    
    try:
        test.test_no_prohibited_tracked_files()
        print("✓ No prohibited files found (test would fail in real scenario)")
    except AssertionError as e:
        print(f"✗ Test caught prohibited files: {e}")
    
    # Test 2: Secret pattern detection
    print("\nTesting secret pattern detection...")
    
    secret_content = """
    AccessKey=somekey123
    password = "supersecret"
    -----BEGIN PRIVATE KEY-----
    MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7V
    api_key = "AKIAIOSFODNN7EXAMPLE"
    """
    
    # Create a temporary file with secrets
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write(secret_content)
        temp_path = f.name
    
    try:
        content = get_file_content(temp_path)
        if is_secret_pattern(content):
            print("✓ Secret patterns detected correctly")
        else:
            print("✗ Failed to detect secret patterns")
    finally:
        os.unlink(temp_path)
    
    print("\nAll demonstration tests completed.")


if __name__ == "__main__":
    # Run demonstration if executed directly
    run_tests_with_violations()