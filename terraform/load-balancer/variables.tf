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

variable "domain" {
  description = "Your own domain (e.g. app.example.com). Empty = <LB_IP>.nip.io"
  type        = string
  default     = ""
}
