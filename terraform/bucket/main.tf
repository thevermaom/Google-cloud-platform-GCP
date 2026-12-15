# main.tf - STEP 4: a storage bucket (like AWS S3). The app saves order receipts here.

resource "google_storage_bucket" "data" {
  name                        = "${var.project_id}-app-data" # Bucket names are global, so include the project ID
  location                    = var.region                   # Stored in Mumbai
  uniform_bucket_level_access = true                         # Permissions apply to the whole bucket, not file by file
  public_access_prevention    = "enforced"                   # Can never be made public; the app hands files out itself
  force_destroy               = true                         # Allow deleting the bucket even if it still has files
}
