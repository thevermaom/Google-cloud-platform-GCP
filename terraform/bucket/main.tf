# Cloud Storage bucket (similar to S3). The app stores order receipts here.
# Apply after: apis/.

resource "google_storage_bucket" "data" {
  name                        = "${var.project_id}-app-data"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced" # Never public; the app serves files itself
  force_destroy               = true
}
