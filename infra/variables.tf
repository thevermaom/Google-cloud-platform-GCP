variable "project_id" {
  description = "GCP project ID (not the display name), e.g. my-first-project-123456"
  type        = string
}

variable "region" {
  description = "Region for subnet, Cloud Run, Cloud SQL, Redis, bucket. asia-south1 = Mumbai, asia-south2 = Delhi."
  type        = string
  default     = "asia-south1"
}

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "backoffice"
}

variable "github_repo" {
  description = "GitHub repo allowed to deploy, in 'owner/repo' form"
  type        = string
}

variable "domain" {
  description = "Your own domain for the app (e.g. app.example.com). Leave empty to use <LB_IP>.nip.io"
  type        = string
  default     = ""
}

variable "subnet_cidr" {
  description = "CIDR of the app subnet (Cloud Run Direct VPC egress uses IPs from here)"
  type        = string
  default     = "10.10.0.0/24"
}
