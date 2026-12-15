# STEP 1. Switch on the Google Cloud services we use.
# A new project has most of them switched off.

locals {
  apis = [
    "compute.googleapis.com",             # Network + load balancer
    "run.googleapis.com",                 # Cloud Run
    "sqladmin.googleapis.com",            # Cloud SQL
    "redis.googleapis.com",               # Redis
    "servicenetworking.googleapis.com",   # Private IPs for Cloud SQL and Redis
    "artifactregistry.googleapis.com",    # Docker images
    "secretmanager.googleapis.com",       # Passwords
    "storage.googleapis.com",             # Buckets
    "iam.googleapis.com",                 # Service accounts
    "iamcredentials.googleapis.com",      # GitHub login (no keys)
    "sts.googleapis.com",                 # GitHub login (no keys)
    "cloudresourcemanager.googleapis.com" # Project permissions
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis) # One resource per API in the list
  service            = each.value
  disable_on_destroy = false # Leave APIs on if this folder is deleted
}
