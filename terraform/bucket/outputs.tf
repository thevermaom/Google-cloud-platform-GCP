# outputs.tf: values other folders need (iam/, cloudrun/).

# The bucket's name
output "bucket_name" {
  value = google_storage_bucket.data.name # gold-gadget-457322-s4-app-data
}
