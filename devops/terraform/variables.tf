# Terraform input variables for Contract Management System VM infrastructure

variable "subscription_id" {
  description = "Azure Subscription ID where resources will be provisioned"
  type        = string
}

variable "resource_group_name" {
  description = "Name of the Azure Resource Group"
  type        = string
}

variable "location" {
  description = "Azure region/location for all resources"
  type        = string
  default     = "centralindia"
}

variable "tags" {
  description = "Common tags applied to all Azure resources"
  type        = map(string)
  default     = {}
}

variable "name_prefix" {
  description = "Prefix used for naming created Azure resources"
  type        = string
  default     = "cmsdev"
}

variable "vnet_address_space" {
  description = "CIDR address space for the Virtual Network"
  type        = string
}

variable "subnet_address_prefix" {
  description = "CIDR address prefix for the VM subnet"
  type        = string
}

variable "ssh_allowed_cidr" {
  description = "Source CIDR block allowed to SSH (port 22) into the VM"
  type        = string
}

variable "app_allowed_ports" {
  description = "List of inbound TCP application ports to allow through the NSG"
  type        = list(number)
  default     = [8000, 5173]
}

variable "vm_size" {
  description = "Azure VM size/SKU"
  type        = string
  default     = "Standard_B2s"
}

variable "admin_username" {
  description = "Administrator username for the Linux VM"
  type        = string
}

variable "admin_ssh_public_key" {
  description = "SSH public key content for the VM admin user"
  type        = string
}

variable "os_disk_size_gb" {
  description = "OS disk size in GB"
  type        = number
  default     = 30
}

variable "ubuntu_sku" {
  description = "Ubuntu Server image SKU (paired with the offer in main.tf)"
  type        = string
  default     = "20_04-lts"
}
