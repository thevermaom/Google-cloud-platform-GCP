# Settings for this folder. Change a default here to change it everywhere in this folder.

variable "project_id" {
  description = "GCP project ID"
  type        = string
  default     = "gold-gadget-457322-s4"
}

variable "region" {
  description = "Region (asia-south1 = Mumbai)"
  type        = string
  default     = "asia-south1"
}

variable "github_repo" {
  description = "The only GitHub repo allowed to deploy (owner/repo)"
  type        = string
  default     = "thevermaom/Google-cloud-platform-GCP"
}
