# Inputs used in this folder.

variable "project_id" {
  description = "GCP project ID"
  type        = string
  default     = "gold-gadget-457322-s4"
}

variable "region" {
  description = "Region for all regional resources (asia-south1 = Mumbai)"
  type        = string
  default     = "asia-south1"
}

variable "subnet_cidr" {
  description = "IP range of the app subnet (Cloud Run gets its private IPs from here)"
  type        = string
  default     = "10.10.0.0/24"
}
