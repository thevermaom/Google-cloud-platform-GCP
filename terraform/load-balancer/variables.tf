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

variable "domain" {
  description = "Your own domain, e.g. app.example.com. Leave empty to use <IP>.nip.io"
  type        = string
  default     = ""
}
