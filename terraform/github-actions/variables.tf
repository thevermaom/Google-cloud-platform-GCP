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

variable "github_repo" {
  description = "The only GitHub repo allowed to deploy, as owner/repo"
  type        = string
  default     = "thevermaom/Google-cloud-platform-GCP"
}
