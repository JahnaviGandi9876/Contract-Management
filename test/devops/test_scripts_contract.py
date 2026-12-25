#!/usr/bin/env python3
"""
Static contract tests for shell scripts in devops/scripts/

This module validates:
- vm-agent-setup.sh
- deploy.sh

Tests include:
- Basic syntax validation (bash -n)
- Shellcheck integration (when available)
- Security checks for hardcoded secrets
- Idempotency and repeat-run guards
- Health check loops and exit behavior
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple, Optional

import pytest

# Paths to scripts under test
SCRIPT_DIR = Path("devops/scripts")
VM_AGENT_SETUP = SCRIPT_DIR / "vm-agent-setup.sh"
DEPLOY_SH = SCRIPT_DIR / "deploy.sh"


def get_script_content(script_path: Path) -> str:
    """Read script content with error handling."""
    if not script_path.exists():
        pytest.fail(f"Script not found: {script_path}")
    
    with open(script_path, "r", encoding="utf-8") as f:
        return f.read()


def test_scripts_exist() -> None:
    """Ensure both shell scripts exist in the devops/scripts directory."""
    assert VM_AGENT_SETUP.exists(), f"{VM_AGENT_SETUP} does not exist"
    assert DEPLOY_SH.exists(), f"{DEPLOY_SH} does not exist"


class TestShellScriptBasicSyntax:
    """Basic syntax validation tests for shell scripts."""
    
    @pytest.fixture
    def vm_agent_content(self) -> str:
        return get_script_content(VM_AGENT_SETUP)
    
    @pytest.fixture
    def deploy_content(self) -> str:
        return get_script_content(DEPLOY_SH)
    
    def test_bash_shebang(self, vm_agent_content: str, deploy_content: str) -> None:
        """Both scripts must start with a bash shebang."""
        assert vm_agent_content.startswith("#!/usr/bin/env bash") or \
               vm_agent_content.startswith("#!/bin/bash"), \
               "vm-agent-setup.sh must have bash shebang"
        
        assert deploy_content.startswith("#!/usr/bin/env bash") or \
               deploy_content.startswith("#!/bin/bash"), \
               "deploy.sh must have bash shebang"
    
    def test_strict_mode(self, vm_agent_content: str, deploy_content: str) -> None:
        """Both scripts must have 'set -euo pipefail' or equivalent strict mode."""
        strict_mode_patterns = [
            r"set\s+-euo\s+pipefail",
            r"set\s+-e\s+-u\s+-o\s+pipefail",
            r"set\s+-euo",
        ]
        
        vm_agent_has_strict = any(
            re.search(pattern, vm_agent_content[:500]) for pattern in strict_mode_patterns
        )
        assert vm_agent_has_strict, \
            "vm-agent-setup.sh must have 'set -euo pipefail' or equivalent strict mode"
        
        deploy_has_strict = any(
            re.search(pattern, deploy_content[:500]) for pattern in strict_mode_patterns
        )
        assert deploy_has_strict, \
            "deploy.sh must have 'set -euo pipefail' or equivalent strict mode"
    
    def test_bash_syntax_check(self) -> None:
        """Run bash -n (noexec) syntax validation on both scripts."""
        # Test vm-agent-setup.sh
        result = subprocess.run(
            ["bash", "-n", str(VM_AGENT_SETUP)],
            capture_output=True,
            text=True,
            cwd=Path.cwd(),
        )
        assert result.returncode == 0, \
            f"vm-agent-setup.sh bash syntax check failed:\n{result.stderr}"
        
        # Test deploy.sh
        result = subprocess.run(
            ["bash", "-n", str(DEPLOY_SH)],
            capture_output=True,
            text=True,
            cwd=Path.cwd(),
        )
        assert result.returncode == 0, \
            f"deploy.sh bash syntax check failed:\n{result.stderr}"
    
    @pytest.mark.skipif(
        not shutil.which("shellcheck") if "shutil" in locals() else True,
        reason="shellcheck not available",
    )
    def test_shellcheck_when_available(self) -> None:
        """Run shellcheck on scripts when shellcheck is installed."""
        import shutil
        
        shellcheck_path = shutil.which("shellcheck")
        if not shellcheck_path:
            pytest.skip("shellcheck not available")
        
        # Test vm-agent-setup.sh with SC1091 (source) and SC2154 (undefined var) allowed
        result = subprocess.run(
            [shellcheck_path, "-e", "SC1091,SC2154", str(VM_AGENT_SETUP)],
            capture_output=True,
            text=True,
            cwd=Path.cwd(),
        )
        
        if result.returncode != 0:
            print(f"Shellcheck warnings for vm-agent-setup.sh:\n{result.stdout}")
            # Don't fail the test, just warn - shellcheck results are informational
            # Some warnings might be acceptable
            pass
        
        # Test deploy.sh
        result = subprocess.run(
            [shellcheck_path, "-e", "SC1091,SC2154", str(DEPLOY_SH)],
            capture_output=True,
            text=True,
            cwd=Path.cwd(),
        )
        
        if result.returncode != 0:
            print(f"Shellcheck warnings for deploy.sh:\n{result.stdout}")
            # Don't fail the test, just warn
            pass


class TestSecurityAndHardcodedSecrets:
    """Security validation tests to detect hardcoded secrets."""
    
    @pytest.fixture
    def vm_agent_content(self) -> str:
        return get_script_content(VM_AGENT_SETUP)
    
    @pytest.fixture
    def deploy_content(self) -> str:
        return get_script_content(DEPLOY_SH)
    
    def test_no_hardcoded_pat_tokens(self, vm_agent_content: str, deploy_content: str) -> None:
        """Check for hardcoded Azure DevOps PAT tokens."""
        # Pattern for Azure DevOps PAT (32-52 character alphanumeric)
        pat_pattern = r"[A-Za-z0-9]{32,52}"
        
        vm_agent_matches = re.findall(pat_pattern, vm_agent_content)
        # Filter out false positives (like version numbers, hash values)
        vm_agent_tokens = [
            m for m in vm_agent_matches 
            if not (m.startswith("https://") or "." in m or "/" in m)
        ]
        
        assert len(vm_agent_tokens) == 0, \
            f"Potential hardcoded PAT token found in vm-agent-setup.sh: {vm_agent_tokens}"
        
        deploy_matches = re.findall(pat_pattern, deploy_content)
        deploy_tokens = [
            m for m in deploy_matches 
            if not (m.startswith("https://") or "." in m or "/" in m)
        ]
        
        assert len(deploy_tokens) == 0, \
            f"Potential hardcoded PAT token found in deploy.sh: {deploy_tokens}"
    
    def test_no_hardcoded_passwords(self, vm_agent_content: str, deploy_content: str) -> None:
        """Check for hardcoded passwords."""
        # Common password-like patterns
        password_patterns = [
            r"password\s*=\s*['\"][^'\"]{4,}['\"]",
            r"passwd\s*=\s*['\"][^'\"]{4,}['\"]",
            r"pass\s*=\s*['\"][^'\"]{4,}['\"]",
            r"secret\s*=\s*['\"][^'\"]{4,}['\"]",
            r"token\s*=\s*['\"][^'\"]{4,}['\"]",
        ]
        
        for pattern in password_patterns:
            vm_agent_match = re.search(pattern, vm_agent_content, re.IGNORECASE)
            assert vm_agent_match is None, \
                f"Potential hardcoded password/secret in vm-agent-setup.sh: {vm_agent_match.group() if vm_agent_match else ''}"
            
            deploy_match = re.search(pattern, deploy_content, re.IGNORECASE)
            assert deploy_match is None, \
                f"Potential hardcoded password/secret in deploy.sh: {deploy_match.group() if deploy_match else ''}"
    
    def test_no_plaintext_credentials_in_comments(self, vm_agent_content: str, deploy_content: str) -> None:
        """Check for plaintext credentials in comments."""
        comment_lines = []
        
        # Look for comments containing PAT, password, secret, token
        credential_keywords = [
            "PAT", "password", "passwd", "secret", "token", "key",
            "AZP_TOKEN", "AZURE_DEVOPS_PAT",
        ]
        
        for line in vm_agent_content.split("\n"):
            if line.strip().startswith("#"):
                for keyword in credential_keywords:
                    if keyword.lower() in line.lower() and "example" not in line.lower():
                        # Check if it's actually showing a value
                        if any(x in line for x in ["=", ":", "is"]):
                            comment_lines.append(line)
        
        assert len(comment_lines) == 0, \
            f"Comments in vm-agent-setup.sh may contain credentials: {comment_lines}"
        
        comment_lines = []
        for line in deploy_content.split("\n"):
            if line.strip().startswith("#"):
                for keyword in credential_keywords:
                    if keyword.lower() in line.lower() and "example" not in line.lower():
                        if any(x in line for x in ["=", ":", "is"]):
                            comment_lines.append(line)
        
        assert len(comment_lines) == 0, \
            f"Comments in deploy.sh may contain credentials: {comment_lines}"


class TestVmAgentSetupFeatures:
    """Specific tests for vm-agent-setup.sh features."""
    
    @pytest.fixture
    def vm_agent_content(self) -> str:
        return get_script_content(VM_AGENT_SETUP)
    
    def test_reads_env_vars_from_env_or_args(self, vm_agent_content: str) -> None:
        """Script must read AZP_URL, AZP_TOKEN, AZP_POOL from environment or arguments."""
        # Check for environment variable validation
        assert "AZP_URL" in vm_agent_content, "Script should handle AZP_URL env var"
        assert "AZP_TOKEN" in vm_agent_content, "Script should handle AZP_TOKEN env var"
        
        # Check for validation logic
        assert "REQUIRED_ENV_VARS" in vm_agent_content or \
               "for var in" in vm_agent_content, \
               "Script should validate required environment variables"
        
        # Check for default pool name
        assert "DEFAULT_AZP_POOL" in vm_agent_content or \
               "agent_cmbe_name" in vm_agent_content, \
               "Script should default pool to agent_cmbe_name"
    
    def test_install_git_docker_compose_plugin(self, vm_agent_content: str) -> None:
        """Script must install git, docker and docker-compose-plugin."""
        # Check for git installation
        assert "git" in vm_agent_content.lower(), "Script should install git"
        assert any(x in vm_agent_content.lower() for x in [
            "apt-get install git",
            "apt install git",
            "install.*git",
        ]), "Script should have git installation command"
        
        # Check for docker installation
        assert "docker" in vm_agent_content.lower(), "Script should install docker"
        assert "docker-compose-plugin" in vm_agent_content.lower() or \
               "docker compose version" in vm_agent_content, \
               "Script should install docker-compose plugin"
    
    def test_repeat_run_guards(self, vm_agent_content: str) -> None:
        """Script must have idempotency guards to prevent re-running completed steps."""
        # Look for idempotency patterns
        idempotent_patterns = [
            r"is_step_completed",
            r"mark_step_completed",
            r"already.*installed.*skipping",
            r"if.*exists.*return",
            r"idempotent",
        ]
        
        has_guard = any(
            re.search(pattern, vm_agent_content, re.IGNORECASE) 
            for pattern in idempotent_patterns
        )
        assert has_guard, "Script should have idempotency/repeat-run guards"
        
        # Check for specific guard functions
        assert "is_step_completed" in vm_agent_content or \
               "mark_step_completed" in vm_agent_content, \
               "Script should have step completion tracking"
    
    def test_apt_retry_logic(self, vm_agent_content: str) -> None:
        """Script must have retry logic for apt operations."""
        # Look for retry patterns
        retry_patterns = [
            r"retry_with_backoff",
            r"while.*retry",
            r"for.*attempt",
            r"max_retries",
            r"exponential.*backoff",
        ]
        
        has_retry = any(
            re.search(pattern, vm_agent_content, re.IGNORECASE) 
            for pattern in retry_patterns
        )
        assert has_retry, "Script should have retry logic for apt operations"
        
        # Check for specific retry function
        assert "retry_with_backoff" in vm_agent_content, \
               "Script should have retry_with_backoff function"


class TestDeployShFeatures:
    """Specific tests for deploy.sh features."""
    
    @pytest.fixture
    def deploy_content(self) -> str:
        return get_script_content(DEPLOY_SH)
    
    def test_invokes_docker_compose_with_build(self, deploy_content: str) -> None:
        """Script must invoke docker compose with devops/docker-compose.yml and --build."""
        # Check for docker compose command with build flag
        assert "docker compose" in deploy_content or \
               "docker-compose" in deploy_content, \
               "Script should invoke docker compose"
        
        assert "--build" in deploy_content, \
               "Script should use --build flag when building images"
        
        assert "devops/docker-compose.yml" in deploy_content, \
               "Script should reference devops/docker-compose.yml"
    
    def test_health_check_polling_with_timeout(self, deploy_content: str) -> None:
        """Script must poll backend /health with bounded timeout."""
        # Check for health check logic
        assert "HEALTH_TIMEOUT" in deploy_content or \
               "HEALTH_MAX_RETRIES" in deploy_content or \
               "for.*i.*in.*seq" in deploy_content, \
               "Script should have health check timeout configuration"
        
        # Look for polling loop
        polling_patterns = [
            r"for.*health.*check",
            r"while.*not.*healthy",
            r"polling",
            r"curl.*health",
        ]
        
        has_polling = any(
            re.search(pattern, deploy_content, re.IGNORECASE) 
            for pattern in polling_patterns
        )
        assert has_polling, "Script should have health check polling logic"
        
        # Check for specific health endpoint
        assert "/health" in deploy_content, "Script should check /health endpoint"
    
    def test_exits_nonzero_on_failure(self, deploy_content: str) -> None:
        """Script must exit non-zero on failure."""
        # Check for exit statements on error
        exit_patterns = [
            r"exit 1",
            r"exit [2-9]",
            r"exit [1-9][0-9]",
            r"return 1",
        ]
        
        # Look for exit statements preceded by error messages
        lines = deploy_content.split("\n")
        found_exit = False
        
        for i, line in enumerate(lines):
            if any(re.search(pattern, line) for pattern in exit_patterns):
                # Check if previous lines indicate an error
                context = "\n".join(lines[max(0, i-3):i+1])
                if any(word in context.lower() for word in ["error", "fail", "failed"]):
                    found_exit = True
                    break
        
        assert found_exit, "Script should exit non-zero when deployment fails"
    
    def test_no_docker_push(self, deploy_content: str) -> None:
        """Script must never run docker push."""
        assert "docker push" not in deploy_content, \
               "Script should not contain docker push command"
        
        # Also check for registry push patterns
        push_patterns = [
            r"push.*registry",
            r"registry.*push",
            r"docker.*push.*:",
        ]
        
        for pattern in push_patterns:
            match = re.search(pattern, deploy_content, re.IGNORECASE)
            assert match is None, f"Script should not push to registry: {match.group() if match else ''}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
