# Infrastructure Cost Estimate — Contract Management System

Estimated Azure infrastructure cost for the Terraform configuration in `devops/terraform/` ([main.tf](../../devops/terraform/main.tf), [variables.tf](../../devops/terraform/variables.tf), [outputs.tf](../../devops/terraform/outputs.tf)), ordered from **highest cost to lowest cost**.

## Assumptions & Pricing Source
- **Region:** `centralindia` (default in `devops/terraform/variables.tf`)
- **Pricing Model:** Pay-As-You-Go retail rates from the Azure Retail Prices API (USD)
- **Date Checked:** 2026-12-27
- **Evaluation Duration:** **1 week = 168 hours** (7 days × 24 hours)
- **Monthly Reference:** 730 hours
- **Taxes / Discounts:** Excludes GST/taxes and any Enterprise Agreement (EA) / CSP discounts

---

## Infrastructure Resources (Ordered Highest to Lowest Cost)

| Rank | Resource | Terraform Resource | SKU / Specification | Unit Rate (USD) | 1 Week (168 hrs, 24×7) | 1 Month (730 hrs, 24×7) | Share of Total |
|---|---|---|---|---:|---:|---:|---:|
| 1 | Linux Virtual Machine (Compute) | `azurerm_linux_virtual_machine.main` | `Standard_B2s` (2 vCPU, 4 GB RAM, Ubuntu) | `$0.0448 / hr` | **$7.53** | $32.70 | 83.9% |
| 2 | Static Public IPv4 Address | `azurerm_public_ip.vm_public_ip` | `Standard` SKU, Static IPv4 | `$0.005 / hr` | **$0.84** | $3.65 | 9.4% |
| 3 | OS Managed Disk | `azurerm_linux_virtual_machine.main` (`os_disk`) | `StandardSSD_LRS`, 30 GB (billed at `E4 LRS` 32 GiB tier) | `$2.64 / mo` | **$0.61** | $2.64 | 6.8% |
| 4 | Disk I/O Transactions *(variable)* | `azurerm_linux_virtual_machine.main` (`os_disk`) | Standard SSD read/write transactions | Usage-based | **~$0.00–$0.05** | ~$0.05–$0.20 | <0.5% |
| 5 | Outbound Data Transfer *(variable)* | VM / Public IP egress | First 100 GB/month free on Azure; inbound free | Free (≤100 GB/mo) | **$0.00** | $0.00 | 0.0% |
| 6 | Resource Group | `azurerm_resource_group.main` | Logical container | Free | **$0.00** | $0.00 | 0.0% |
| 7 | Virtual Network | `azurerm_virtual_network.main` | `10.0.0.0/16` | Free | **$0.00** | $0.00 | 0.0% |
| 8 | Subnet | `azurerm_subnet.main` | `10.0.1.0/24` | Free | **$0.00** | $0.00 | 0.0% |
| 9 | Network Security Group | `azurerm_network_security_group.main` | Inbound rules: SSH `22`, app ports `8000`, `5173` | Free | **$0.00** | $0.00 | 0.0% |
| 10 | Network Interface (NIC) | `azurerm_network_interface.main` | Dynamic private IP + Public IP attachment | Free | **$0.00** | $0.00 | 0.0% |
| 11 | NSG Associations (Subnet & NIC) | `azurerm_subnet_network_security_group_association.main`, `azurerm_network_interface_security_group_association.main` | NSG binding | Free | **$0.00** | $0.00 | 0.0% |
| 12 | Random Naming Suffix | `random_string.suffix` | Terraform local resource | Free | **$0.00** | $0.00 | 0.0% |
| | **Total (Base Estimate)** | | | | **~$8.97 USD** | **~$38.99 USD** | **100%** |

> **Recommended Approval Amount (1 Week):** **$10 – $12 USD** *(includes a small buffer for disk transactions, minor egress, and rounding; excludes GST/taxes).*

---

## Scenario Comparison (1 Week)

| Scenario | VM Running Hours | Compute (`Standard_B2s`) | Static IP (`Standard`) | OS Disk (`E4 LRS`) | Total (Est.) |
|---|---:|---:|---:|---:|---:|
| **24×7 Running** (default) | 168 hrs | $7.53 | $0.84 | $0.61 | **$8.97 USD** |
| **Business Hours** (5 days × 10 hrs, deallocated otherwise) | 50 hrs | $2.24 | $0.84 | $0.61 | **$3.69 USD** |

*Note: Azure continues to bill the OS Managed Disk and Standard Static Public IPv4 while a VM is stopped/deallocated. All billing stops only after resources are deleted.*

---

## Notes & Cost-Control Plan
- **Calculation Formulas:**
  - VM Compute (1 week): `168 × $0.0448 = $7.5264 ≈ $7.53`
  - Static Public IP (1 week): `168 × $0.005 = $0.84`
  - OS Disk (1 week): `$2.64 × (168 / 730) = $0.6076 ≈ $0.61`
- **No Container Registry Cost:** Images are built locally on the VM with no ACR/registry push, so container registry cost is `$0.00`.
- **Region / SKU Changes:** Updating `location`, `vm_size`, or `os_disk_size_gb` in `terraform.tfvars` will change these estimates.
- **Teardown:** Run `terraform destroy -var-file="terraform.tfvars"` from `devops/terraform/` once the 1-week evaluation is complete to eliminate all ongoing charges.

---

## Approval Request Summary

> **Infrastructure Cost Approval — Contract Management System (Azure Dev/Eval VM)**
> - **Region:** `centralindia`
> - **Duration:** 1 week (168 hours, 24×7)
> - **Billable Resources (costwise):** `Standard_B2s` Linux VM (**$7.53**), Standard Static Public IPv4 (**$0.84**), 30 GB Standard SSD `E4 LRS` (**$0.61**)
> - **Estimated Total:** **$8.97 USD** *(requesting **$10–$12 USD** incl. minor buffer, excl. tax)*
> - **Cleanup:** Resources will be removed via `terraform destroy` at the end of the 1-week evaluation.
