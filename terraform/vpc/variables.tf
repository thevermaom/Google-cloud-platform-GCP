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

variable "subnet_cidr" {
  description = "Private IP range of the subnet"
  type        = string
  default     = "10.10.0.0/24"
}
