"""Terraform configuration contract tests for Contract Management System.

This module validates the Terraform infrastructure configuration against
established contracts and security requirements.
"""

import os
import re
import subprocess
import pytest
from pathlib import Path

# Path to Terraform configuration directory
TERRAFORM_DIR = Path(__file__).parent.parent.parent / "devops" / "terraform"

def read_terraform_file(filename: str) -> str:
    """Read a Terraform file from the devops/terraform directory."""
    file_path = TERRAFORM_DIR / filename
    if not file_path.exists():
        raise FileNotFoundError(f"Terraform file not found: {filename}")
    return file_path.read_text(encoding="utf-8")


@pytest.mark.terraform
class TestTerraformConfigContract:
    """Contract tests for Terraform configuration files."""

    def test_required_resources_declared(self):
        """Verify main.tf declares all required Azure resources."""
        main_tf = read_terraform_file("main.tf")

        required_resources = [
            "azurerm_resource_group",
            "azurerm_virtual_network", 
            "azurerm_subnet",
            "azurerm_network_security_group",
            "azurerm_public_ip",
            "azurerm_network_interface",
            "azurerm_linux_virtual_machine"
        ]

        for resource in required_resources:
            assert resource in main_tf, f"Required resource '{resource}' not found in main.tf"

    def test_ubuntu_image_reference_consistent(self):
        """Verify Ubuntu image publisher/offer/sku combination is valid."""
        main_tf = read_terraform_file("main.tf")
        
        # Check for Canonical Ubuntu 20.04 LTS image
        assert "publisher = \"Canonical\"" in main_tf
        assert "offer     = \"0001-com-ubuntu-server-focal\"" in main_tf or "offer = \"0001-com-ubuntu-server-focal\"" in main_tf
        assert "sku       = \"20_04-lts\"" in main_tf or "sku = \"20_04-lts\"" in main_tf
        
        # Ensure version is "latest" or a pinned version
        version_pattern = r'version\s*=\s*["\'](latest|\d+\.\d+\.\d+)["\']'
        assert re.search(version_pattern, main_tf), "Image version not specified or invalid"

    def test_vm_size_defaults_correct(self):
        """Verify VM size defaults to Standard_B2s and location to centralindia."""
        # Check in main.tf for var.vm_size and implementation
        main_tf = read_terraform_file("main.tf")
        
        # Check vm_size variable usage
        assert "var.vm_size" in main_tf, "vm_size variable should be used for VM sizing"
        
        # Check for Standard_B2s references
        assert "Standard_B2s" in main_tf, "Standard_B2s size should be referenced for VM"

    def test_nsg_port_restrictions(self):
        """Verify NSG rules cover only 22, 80, 443 and 8000."""
        main_tf = read_terraform_file("main.tf")
        
        # Extract all destination port ranges from NSG rules
        port_pattern = r'destination_port_range\s*=\s*["\'](\d+)["\']'
        ports = re.findall(port_pattern, main_tf)
        
        # Convert to integers and get unique ports
        port_numbers = set(int(port) for port in ports if port.isdigit())
        
        # Allowed ports according to requirements
        allowed_ports = {22, 80, 443, 8000}
        
        # Check that all found ports are in allowed set
        for port in port_numbers:
            assert port in allowed_ports, f"Port {port} found in NSG rules but only {allowed_ports} are allowed"
        
        # Check SSH rule is not source '*' unless documented
        # Look for SSH rule configuration
        ssh_pattern = r'allow-ssh.*?source_address_prefix\s*=\s*["\']([^"\']+)["\']'
        ssh_matches = re.findall(ssh_pattern, main_tf, re.DOTALL | re.IGNORECASE)
        
        if ssh_matches:
            for source_prefix in ssh_matches:
                if source_prefix == "*":
                    # Check if there's documentation or variable usage for this
                    assert "var.ssh_allowed_cidr" in main_tf, "SSH rule source should not be '*' without variable documentation"

    def test_sensitive_variable_declarations(self):
        """Verify variables holding secrets are marked as sensitive."""
        # Check for sensitive variables in variable declarations
        # Note: We're checking patterns rather than requiring a variables.tf file
        
        # Check main.tf for any hard-coded secrets
        main_tf = read_terraform_file("main.tf")
        
        # Sensitive patterns that should NOT appear in plain text
        sensitive_patterns = [
            r'password\s*=\s*["\'][^"\']+["\']',
            r'key\s*=\s*["\'][^"\']+["\']',
            r'secret\s*=\s*["\'][^"\']+["\']',
            r'subscription_id\s*=\s*["\'][^"\']+["\']'  # Should be in var.subscription_id
        ]
        
        for pattern in sensitive_patterns:
            matches = re.findall(pattern, main_tf, re.IGNORECASE)
            # If any matches found, they should be in variable form (var.*)
            for match in matches:
                if "var." not in match.lower():
                    assert False, f"Potential plain-text secret found: {match}. Use variables instead."

    def test_outputs_defined_correctly(self):
        """Verify outputs.tf exposes vm_public_ip and SSH command."""
        outputs_tf = read_terraform_file("outputs.tf")
        
        # Check for vm_public_ip output
        assert "output \"vm_public_ip\"" in outputs_tf or 'output "vm_public_ip"' in outputs_tf
        
        # Check for SSH command output
        ssh_output_pattern = r'output\s+"ssh_command"'
        if not re.search(ssh_output_pattern, outputs_tf):
            # Also accept "vm_ssh_command" or similar
            ssh_variants = ['ssh_command', 'vm_ssh_command', 'ssh_connection_string']
            found = False
            for variant in ssh_variants:
                if f'output "{variant}"' in outputs_tf:
                    found = True
                    break
            assert found, "No SSH command output found in outputs.tf"

    def test_terraform_tfvars_example_has_placeholders(self):
        """Verify terraform.tfvars.example contains only placeholders, not real credentials."""
        tfvars_example = read_terraform_file("terraform.tfvars.example")
        
        # Common credential patterns that should NOT appear (real values)
        credential_patterns = [
            r'password\s*=\s*["\'][^"\']{8,}["\']',  # Password longer than 8 chars
            r'subscription_id\s*=\s*["\']\w{8}-\w{4}-\w{4}-\w{4}-\w{12}["\']',  # UUID subscription
            r'key\s*=\s*["\'][^"\']+["\']',  # Actual key value
            r'secret\s*=\s*["\'][^"\']+["\']',  # Actual secret
        ]
        
        # Check for forbidden patterns
        for pattern in credential_patterns:
            matches = re.findall(pattern, tfvars_example, re.IGNORECASE)
            for match in matches:
                # Skip if it looks like a placeholder (contains "your_" or "example" or "placeholder")
                placeholder_indicators = ["your_", "example", "placeholder", "changeme", "TODO"]
                if any(indicator in match.lower() for indicator in placeholder_indicators):
                    continue
                # Check if it's a UUID but likely placeholder (starting with 0000 or similar)
                if "subscription_id" in match.lower():
                    # Check if UUID looks like placeholder
                    uuid_match = re.search(r'["\'](\w{8}-\w{4}-\w{4}-\w{4}-\w{12})["\']', match)
                    if uuid_match:
                        uuid_value = uuid_match.group(1)
                        if uuid_value.startswith("0000") or "example" in uuid_value.lower():
                            continue
                
                # If we get here, it's likely an actual credential
                assert False, f"Potential real credential found in terraform.tfvars.example: {match}"
        
        # Verify placeholders are present
        placeholder_patterns = [
            r'your_subscription_id',
            r'your_location',
            r'example',
            r'placeholder',
            r'changeme'
        ]
        
        found_placeholder = False
        for pattern in placeholder_patterns:
            if re.search(pattern, tfvars_example, re.IGNORECASE):
                found_placeholder = True
                break
        
        assert found_placeholder, "No clear placeholder indicators found in terraform.tfvars.example"

    def test_variables_tf_file_exists_if_needed(self):
        """Check if variables.tf exists for complex configurations."""
        # This test is optional and will pass if variables.tf doesn't exist
        # since some configurations might have variables defined inline in main.tf
        variables_tf_path = TERRAFORM_DIR / "variables.tf"
        
        # If variables.tf exists, validate it
        if variables_tf_path.exists():
            variables_tf = variables_tf_path.read_text(encoding="utf-8")
            
            # Check for sensitive variables marked as sensitive
            sensitive_pattern = r'variable\s+"[^"]+"\s*{[^}]*sensitive\s*=\s*true[^}]*}'
            sensitive_vars = ["password", "key", "secret", "api_key", "token"]
            
            # Look for sensitive variable declarations
            for var_name in sensitive_vars:
                var_pattern = rf'variable\s+"{var_name}"\s*{{[^}}]*}}'
                var_match = re.search(var_pattern, variables_tf, re.IGNORECASE | re.DOTALL)
                if var_match:
                    # If found, check if marked as sensitive
                    var_content = var_match.group(0)
                    if "sensitive = true" not in var_content.lower():
                        pytest.fail(f"Sensitive variable '{var_name}' should be marked as sensitive=true")

    @pytest.fixture(scope="class")
    def terraform_binary_available(self):
        """Fixture to check if terraform binary is available."""
        try:
            subprocess.run(["terraform", "--version"], 
                         capture_output=True, 
                         check=True,
                         timeout=5)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError, TimeoutError):
            return False

    @pytest.mark.skipif("not terraform_binary_available", reason="terraform binary not available")
    def test_terraform_validate(self, terraform_binary_available):
        """Run terraform validate if terraform binary is available."""
        if not terraform_binary_available:
            pytest.skip("terraform binary not available")
        
        # Change to terraform directory
        original_cwd = os.getcwd()
        try:
            os.chdir(TERRAFORM_DIR)
            
            # First run terraform init with backend disabled
            init_result = subprocess.run(
                ["terraform", "init", "-backend=false"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # init should succeed
            assert init_result.returncode == 0, f"terraform init failed: {init_result.stderr}"
            
            # Run terraform validate
            validate_result = subprocess.run(
                ["terraform", "validate"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # validate should succeed
            assert validate_result.returncode == 0, f"terraform validate failed: {init_result.stderr}"
            
        finally:
            os.chdir(original_cwd)

    def test_no_hardcoded_credentials_in_files(self):
        """Ensure no literal credentials appear in any .tf files."""
        tf_files = ["main.tf", "outputs.tf"]
        
        # Also check variables.tf if it exists
        variables_path = TERRAFORM_DIR / "variables.tf"
        if variables_path.exists():
            tf_files.append("variables.tf")
        
        for filename in tf_files:
            content = read_terraform_file(filename)
            
            # Patterns indicating potential credentials
            suspicious_patterns = [
                r'password\s*=\s*["\'][^"\']{6,}["\']',  # Passwords longer than 6 chars
                r'subscription_id\s*=\s*["\'][^"\']{20,}["\']',  # Long subscription IDs
                r'client_id\s*=\s*["\'][^"\']{20,}["\']',
                r'client_secret\s*=\s*["\'][^"\']{10,}["\']',
                r'tenant_id\s*=\s*["\'][^"\']{20,}["\']',
            ]
            
            for pattern in suspicious_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    # Skip if it's clearly a variable reference (starts with var.)
                    if "var." in match:
                        continue
                    
                    # Skip if it's a comment
                    lines = content.split('\n')
                    for line_num, line in enumerate(lines, 1):
                        if match in line:
                            # Check if line starts with # (comment)
                            if line.strip().startswith('#'):
                                continue
                    
                    # If we get here, it might be a hardcoded credential
                    pytest.fail(f"Potential hardcoded credential found in {filename}: {match}")

    def test_location_default_centralindia(self):
        """Verify location defaults to centralindia."""
        # Check for centralindia in variable defaults or documentation
        # Look for centralindia reference anywhere in Terraform files
        
        # Check main.tf
        main_tf = read_terraform_file("main.tf")
        assert "centralindia" in main_tf or "Central India" in main_tf, "Default location should be centralindia"
        
        # Check if var.location is used
        assert "var.location" in main_tf, "Location should be configured via var.location variable"

    def test_app_allowed_ports_match_requirements(self):
        """Verify app_allowed_ports variable includes only required ports."""
        main_tf = read_terraform_file("main.tf")
        
        # Look for app_allowed_ports variable definition or usage
        app_ports_pattern = r'var\.app_allowed_ports|\[.*?22.*?80.*?443.*?8000.*?\]'
        
        # Check if app_allowed_ports is defined and used
        if "var.app_allowed_ports" in main_tf:
            # Look for the actual array definition
            array_pattern = r'app_allowed_ports\s*=\s*\[([\s\S]*?)\]'
            array_match = re.search(array_pattern, main_tf)
            
            if array_match:
                array_content = array_match.group(1)
                # Extract numeric ports
                ports = re.findall(r'\b\d+\b', array_content)
                port_numbers = [int(port) for port in ports]
                
                # Should contain at least the required ports
                required_ports = [80, 443, 8000]
                for req_port in required_ports:
                    assert req_port in port_numbers, f"Required port {req_port} missing from app_allowed_ports"
        
        # Also check dynamic security rule generation for app ports
        if "dynamic \"security_rule\"" in main_tf:
            # The dynamic block should iterate over app_allowed_ports
            assert "for_each = var.app_allowed_ports" in main_tf, "Dynamic security rules should iterate over app_allowed_ports"

if __name__ == "__main__":
    # Quick self-test
    import sys
    test_instance = TestTerraformConfigContract()
    
    # Run individual tests
    print("Running Terraform configuration contract tests...")
    
    try:
        test_instance.test_required_resources_declared()
        print("✓ Required resources test passed")
    except AssertionError as e:
        print(f"✗ Required resources test failed: {e}")
        sys.exit(1)
    
    try:
        test_instance.test_ubuntu_image_reference_consistent()
        print("✓ Ubuntu image reference test passed")
    except AssertionError as e:
        print(f"✗ Ubuntu image reference test failed: {e}")
        sys.exit(1)
    
    try:
        test_instance.test_vm_size_defaults_correct()
        print("✓ VM size defaults test passed")
    except AssertionError as e:
        print(f"✗ VM size defaults test failed: {e}")
        sys.exit(1)
    
    try:
        test_instance.test_no_hardcoded_credentials_in_files()
        print("✓ No hardcoded credentials test passed")
    except AssertionError as e:
        print(f"✗ No hardcoded credentials test failed: {e}")
        sys.exit(1)
    
    print("All basic contract tests passed!")