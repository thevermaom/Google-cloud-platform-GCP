# main.tf - STEP 3: where Docker images are stored.
# GitHub Actions builds the app image and pushes it here; Cloud Run pulls it from here.

resource "google_artifact_registry_repository" "app" {
  repository_id = "app"      # Name of the repository
  location      = var.region # Stored in Mumbai, close to Cloud Run
  format        = "DOCKER"   # It holds Docker images
}
