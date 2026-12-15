output "repository_id" {
  value = google_artifact_registry_repository.app.repository_id
}

output "repository_name" {
  value = google_artifact_registry_repository.app.id
}

output "location" {
  value = google_artifact_registry_repository.app.location
}

output "image_base" {
  value = "${google_artifact_registry_repository.app.location}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}"
}
