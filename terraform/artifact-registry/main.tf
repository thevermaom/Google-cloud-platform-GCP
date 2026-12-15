# STEP 3. Where Docker images are stored.
# GitHub Actions builds the app image and pushes it here; Cloud Run pulls it from here.

resource "google_artifact_registry_repository" "app" {
  repository_id = "app"
  location      = var.region
  format        = "DOCKER"
}
