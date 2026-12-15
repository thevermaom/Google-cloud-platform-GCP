# Used by github-actions/
output "repository_id" {
  value = google_artifact_registry_repository.app.repository_id
}

output "repository_name" {
  value = google_artifact_registry_repository.app.id # Full name: projects/.../repositories/app
}

output "location" {
  value = google_artifact_registry_repository.app.location
}
