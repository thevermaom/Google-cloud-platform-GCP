# main.tf - STEP 1: switch on the Google Cloud services we use.
# A new project has most of them switched off.

# A list of services, so we don't have to repeat the resource 12 times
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

# Switch on each service in the list
resource "google_project_service" "apis" {
  for_each           = toset(local.apis) # Make one of these for every item in the list above
  service            = each.value        # The service name for this copy, e.g. "run.googleapis.com"
  disable_on_destroy = false             # If this folder is ever deleted, leave the services switched on
}
