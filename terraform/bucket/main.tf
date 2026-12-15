# STEP 4. A storage bucket (like AWS S3). The app saves order receipts here.

resource "google_storage_bucket" "data" {
  name                        = "${var.project_id}-app-data" # Bucket names are global, so include the project ID
  location                    = var.region
  uniform_bucket_level_access = true       # Permissions apply to the whole bucket
  public_access_prevention    = "enforced" # Never public; the app hands files out itself
  force_destroy               = true       # Allow deleting the bucket even if it has files
}
