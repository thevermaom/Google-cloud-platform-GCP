# Used by iam/ and cloudrun/
output "bucket_name" {
  value = google_storage_bucket.data.name
}
