# The identity Cloud Run runs as (similar to an ECS task role),
# with only the permissions it needs.
# Apply after: bucket/, secrets/.

resource "google_service_account" "runtime" {
  account_id   = "cloudrun-runtime"
  display_name = "Cloud Run runtime SA"
}

# Read and write files in the app bucket (this bucket only)
resource "google_storage_bucket_iam_member" "runtime_bucket" {
  bucket = data.terraform_remote_state.bucket.outputs.bucket_name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.runtime.email}"
}

# Read the DB password
resource "google_secret_manager_secret_iam_member" "runtime_db_password" {
  secret_id = data.terraform_remote_state.secrets.outputs.db_password_secret
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

# Read the kitchen PIN
resource "google_secret_manager_secret_iam_member" "runtime_kitchen_pin" {
  secret_id = data.terraform_remote_state.secrets.outputs.kitchen_pin_secret
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

# Connect to Cloud SQL
resource "google_project_iam_member" "runtime_sql_client" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}
