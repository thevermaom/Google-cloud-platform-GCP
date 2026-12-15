# Turns on the Google Cloud APIs that every other folder needs.
# Apply this folder first.

locals {
  apis = [
    "compute.googleapis.com",             # VPC, load balancer
    "run.googleapis.com",                 # Cloud Run
    "sqladmin.googleapis.com",            # Cloud SQL
    "redis.googleapis.com",               # Memorystore Redis
    "servicenetworking.googleapis.com",   # Private IPs for Cloud SQL / Redis
    "artifactregistry.googleapis.com",    # Docker images
    "secretmanager.googleapis.com",       # Secrets
    "storage.googleapis.com",             # Buckets
    "iam.googleapis.com",                 # Service accounts
    "iamcredentials.googleapis.com",      # Keyless auth for GitHub Actions
    "sts.googleapis.com",                 # Keyless auth for GitHub Actions
    "cloudresourcemanager.googleapis.com" # Project-level IAM
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false # Keep APIs on even if this folder is destroyed
}
