# variables.tf: settings for this folder. Change a default here to change it everywhere in this folder.

# The GCP project everything is created in
variable "project_id" {
  description = "GCP project ID"        # Explains what this setting is for
  type        = string                  # Must be text
  default     = "gold-gadget-457322-s4" # Value used when nothing else is given
}

# The GCP region to use
variable "region" {
  description = "Region (asia-south1 = Mumbai)" # Explains what this setting is for
  type        = string                          # Must be text
  default     = "asia-south1"                   # Mumbai
}

# The private IP range of the subnet
variable "subnet_cidr" {
  description = "Private IP range of the subnet" # Explains what this setting is for
  type        = string                           # Must be text
  default     = "10.10.0.0/24"                   # 256 addresses: 10.10.0.0 to 10.10.0.255
}
