# Terraform variables for Contract Management System VM infrastructure
# Variables are defined here with defaults or marked as required for user input

variable "subscription_id" {
  description = "Azure subscription ID"
  type        = string
  sensitive   = true
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "centralindia"
}

variable "resource_group_name" {
  description = "Name of the Azure resource group"
  type        = string
  default     = "contract-mgmt-rg"
}

variable "name_prefix" {
  description = "Prefix for resource names"
  type        = string
  default     = "contract-mgmt"
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Environment = "dev"
    Project     = "contract-management"
    ManagedBy   = "terraform"
  }
}

variable "vnet_address_space" {
  description = "Address space for the virtual network (CIDR notation)"
  type        = string
  default     = "10.0.0.0/16"
}

variable "subnet_address_prefix" {
  description = "Address prefix for the subnet (CIDR notation)"
  type        = string
  default     = "10.0.1.0/24"
}

variable "ssh_allowed_cidr" {
  description = "CIDR block from which SSH access is allowed"
  type        = string
  default     = "0.0.0.0/0"

  validation {
    condition     = can(cidrhost(var.ssh_allowed_cidr, 0))
    error_message = "ssh_allowed_cidr must be a valid CIDR notation"
  }
}

variable "app_allowed_ports" {
  description = "List of application ports to allow inbound"
  type        = list(number)
  default     = [80, 443, 8000, 5173]

  validation {
    condition     = length(var.app_allowed_ports) <= 10
    error_message = "Maximum 10 application ports allowed"
  }
}

variable "vm_size" {
  description = "Azure VM size"
  type        = string
  default     = "Standard_B2s"

  validation {
    condition     = contains(["Standard_B1s", "Standard_B2s", "Standard_B4ms", "Standard_D2s_v3"], var.vm_size)
    error_message = "vm_size must be one of: Standard_B1s, Standard_B2s, Standard_B4ms, Standard_D2s_v3"
  }
}

variable "admin_username" {
  description = "Administrator username for the VM"
  type        = string
  default     = "azureuser"

  validation {
    condition     = length(var.admin_username) >= 3 && length(var.admin_username) <= 64
    error_message = "admin_username must be between 3 and 64 characters"
  }
}

variable "admin_ssh_public_key" {
  description = "SSH public key for VM authentication"
  type        = string

  validation {
    condition     = can(regex("^ssh-(rsa|ed25519|ed25519-sk|ecdsa-sha2-nistp(256|384|521)|rsa-sha2-256|rsa-sha2-512) AAAA[0-9A-Za-z+/]+[=]{0,3}( .*)?$", var.admin_ssh_public_key))
    error_message = "admin_ssh_public_key must be a valid SSH public key"
  }
}

variable "os_disk_size_gb" {
  description = "OS disk size in GB"
  type        = number
  default     = 64

  validation {
    condition     = var.os_disk_size_gb >= 32 && var.os_disk_size_gb <= 1024
    error_message = "os_disk_size_gb must be between 32GB and 1024GB"
  }
}