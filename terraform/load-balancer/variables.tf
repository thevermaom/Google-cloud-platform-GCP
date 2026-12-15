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

# Your own website address (optional)
variable "domain" {
  description = "Your own domain, e.g. app.example.com. Leave empty to use <IP>.nip.io" # Explains what this setting is for
  type        = string                                                                  # Must be text
  default     = ""                                                                      # Empty = use nip.io
}
