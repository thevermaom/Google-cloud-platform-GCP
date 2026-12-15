# Docker image registry. GitHub Actions pushes the app image here.
# Apply after: apis/.

resource "google_artifact_registry_repository" "app" {
  repository_id = "app"
  location      = var.region
  format        = "DOCKER"
}
