# Runtime identity of the Cloud Run service (≈ ECS task role)
resource "google_service_account" "runtime" {
  account_id   = "cloudrun-runtime"
  display_name = "Cloud Run runtime SA"
  depends_on   = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "runtime_bucket" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_secret_manager_secret_iam_member" "runtime_db_password" {
  secret_id = google_secret_manager_secret.db_password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_secret_manager_secret_iam_member" "runtime_kitchen_pin" {
  secret_id = google_secret_manager_secret.kitchen_pin.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_project_iam_member" "runtime_sql_client" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}
