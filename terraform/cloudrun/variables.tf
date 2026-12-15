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

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "backoffice"
}
