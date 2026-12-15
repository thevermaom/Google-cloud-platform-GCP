# STEP 11. Let GitHub Actions deploy the app, without storing any password or key in GitHub.
#
# How it works ("Workload Identity Federation"):
#   GitHub gives each workflow run a signed ID token -> Google checks it comes from our repo
#   -> the run may act as the "github-deployer" account below for a few minutes.

# A pool + provider = "trust ID tokens from GitHub"
resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "app-github-pool" # "github-pool" is used by another stack in this project
  display_name              = "GitHub Actions"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  display_name                       = "GitHub OIDC"

  # Copy fields from GitHub's token so Google can check them
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  # Only accept tokens from our repo
  attribute_condition = "assertion.repository == \"${var.github_repo}\""

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com" # GitHub's token issuer
  }
}

# The account GitHub Actions works as
resource "google_service_account" "deployer" {
  account_id   = "github-deployer"
  display_name = "GitHub Actions deployer"
}

# Allow runs from our repo to use the deployer account
resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}"
}

# Deployer may: push Docker images
resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  location   = data.terraform_remote_state.artifact_registry.outputs.location
  repository = data.terraform_remote_state.artifact_registry.outputs.repository_name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

# Deployer may: deploy new versions to Cloud Run
resource "google_project_iam_member" "deployer_run" {
  project = var.project_id
  role    = "roles/run.developer"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

# Deployer may: start Cloud Run with the runtime account from iam/
resource "google_service_account_iam_member" "deployer_actas_runtime" {
  service_account_id = data.terraform_remote_state.iam.outputs.runtime_sa_name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}
