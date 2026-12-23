# Terraform outputs for Contract Management System VM infrastructure
# Outputs provide access details for the provisioned Azure VM

output "vm_public_ip" {
  description = "Public IP address of the Azure VM"
  value       = azurerm_public_ip.vm_public_ip.ip_address
}

output "vm_name" {
  description = "Name of the Azure virtual machine" 
  value       = azurerm_linux_virtual_machine.contract_mgmt_vm.name
}

output "resource_group_name" {
  description = "Name of the Azure resource group"
  value       = azurerm_resource_group.main.name
}

output "admin_username" {
  description = "Administrator username for the VM"
  value       = var.admin_username
}

output "ssh_connect_command" {
  description = "SSH command to connect to the VM"
  value       = format("ssh %s@%s", var.admin_username, azurerm_public_ip.vm_public_ip.ip_address)
}

output "application_url" {
  description = "URL for the frontend application (port 5173)"
  value       = format("http://%s:5173", azurerm_public_ip.vm_public_ip.ip_address)
}

output "backend_health_url" {
  description = "URL for the backend health check endpoint (port 8000)"
  value       = format("http://%s:8000/health", azurerm_public_ip.vm_public_ip.ip_address)
}