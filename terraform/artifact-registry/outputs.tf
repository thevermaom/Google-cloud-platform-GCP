# outputs.tf: values github-actions/ needs.

# Short name: app
output "repository_id" {
  value = google_artifact_registry_repository.app.repository_id # Used to build the image name
}

# Full name: projects/.../locations/asia-south1/repositories/app
output "repository_name" {
  value = google_artifact_registry_repository.app.id # Used to give the deployer push permission
}

# Region of the repository
output "location" {
  value = google_artifact_registry_repository.app.location # asia-south1
}
