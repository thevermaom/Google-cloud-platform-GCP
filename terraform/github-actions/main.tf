# main.tf - STEP 11: let GitHub Actions deploy the app, without storing any password or key in GitHub.
#
# How it works ("Workload Identity Federation"):
#   GitHub gives each workflow run a signed ID token -> Google checks it comes from our repo
#   -> the run may act as the "github-deployer" account below for a few minutes.

# A pool: a place to keep "outside identities" Google should trust
resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "app-github-pool" # Pool name ("github-pool" is used by another stack in this project)
  display_name              = "GitHub Actions"  # Name shown in the console
}

# A provider: "trust ID tokens signed by GitHub"
resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id # Inside the pool above
  workload_identity_pool_provider_id = "github-provider"                                                  # Provider name
  display_name                       = "GitHub OIDC"                                                      # Name shown in the console

  # Copy fields from GitHub's token so Google can check them
  attribute_mapping = {
    "google.subject"       = "assertion.sub"        # Who: repo + branch
    "attribute.repository" = "assertion.repository" # Which repo, e.g. thevermaom/Google-cloud-platform-GCP
    "attribute.ref"        = "assertion.ref"        # Which branch, e.g. refs/heads/main
  }

  # Only accept tokens from our repo
  attribute_condition = "assertion.repository == \"${var.github_repo}\""

  # Where GitHub's tokens come from
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com" # GitHub's token issuer
  }
}

# The account GitHub Actions works as
resource "google_service_account" "deployer" {
  account_id   = "github-deployer"         # Becomes github-deployer@<project>.iam.gserviceaccount.com
  display_name = "GitHub Actions deployer" # Name shown in the console
}

# Allow runs from our repo to use the deployer account
resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name                                                                                         # The deployer account
  role               = "roles/iam.workloadIdentityUser"                                                                                             # Permission: log in as this account
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}" # Who: any run from our repo
}

# Deployer may: push Docker images to the repository from artifact-registry/
resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  location   = data.terraform_remote_state.artifact_registry.outputs.location        # Region of the repository
  repository = data.terraform_remote_state.artifact_registry.outputs.repository_name # Which repository
  role       = "roles/artifactregistry.writer"                                       # Permission: push images
  member     = "serviceAccount:${google_service_account.deployer.email}"             # Who: the deployer
}

# Deployer may: deploy new versions to Cloud Run
resource "google_project_iam_member" "deployer_run" {
  project = var.project_id                                            # In this project
  role    = "roles/run.developer"                                     # Permission: deploy Cloud Run services
  member  = "serviceAccount:${google_service_account.deployer.email}" # Who: the deployer
}

# Deployer may: start Cloud Run with the runtime account from iam/
resource "google_service_account_iam_member" "deployer_actas_runtime" {
  service_account_id = data.terraform_remote_state.iam.outputs.runtime_sa_name   # The runtime account (from iam/)
  role               = "roles/iam.serviceAccountUser"                            # Permission: use that account
  member             = "serviceAccount:${google_service_account.deployer.email}" # Who: the deployer
}
