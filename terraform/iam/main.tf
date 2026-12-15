# main.tf - STEP 8: the identity Cloud Run runs as (a "service account"),
# and exactly what it is allowed to do. Nothing more.

# The service account
resource "google_service_account" "runtime" {
  account_id   = "cloudrun-runtime"     # Becomes cloudrun-runtime@<project>.iam.gserviceaccount.com
  display_name = "Cloud Run runtime SA" # Name shown in the console
}

# Allowed: read and write files in our bucket (only this bucket)
resource "google_storage_bucket_iam_member" "runtime_bucket" {
  bucket = data.terraform_remote_state.bucket.outputs.bucket_name   # Which bucket (from bucket/)
  role   = "roles/storage.objectAdmin"                              # Permission: create, read, delete files
  member = "serviceAccount:${google_service_account.runtime.email}" # Who gets it: the account above
}

# Allowed: read the database password
resource "google_secret_manager_secret_iam_member" "runtime_db_password" {
  secret_id = data.terraform_remote_state.secrets.outputs.db_password_secret # Which secret (from secrets/)
  role      = "roles/secretmanager.secretAccessor"                           # Permission: read the secret's value
  member    = "serviceAccount:${google_service_account.runtime.email}"       # Who gets it: the account above
}

# Allowed: read the kitchen PIN
resource "google_secret_manager_secret_iam_member" "runtime_kitchen_pin" {
  secret_id = data.terraform_remote_state.secrets.outputs.kitchen_pin_secret # Which secret (from secrets/)
  role      = "roles/secretmanager.secretAccessor"                           # Permission: read the secret's value
  member    = "serviceAccount:${google_service_account.runtime.email}"       # Who gets it: the account above
}

# Allowed: connect to Cloud SQL
resource "google_project_iam_member" "runtime_sql_client" {
  project = var.project_id                                           # In this project
  role    = "roles/cloudsql.client"                                  # Permission: connect to Cloud SQL
  member  = "serviceAccount:${google_service_account.runtime.email}" # Who gets it: the account above
}
