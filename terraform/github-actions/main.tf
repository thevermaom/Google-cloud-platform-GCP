# Keyless login for GitHub Actions (Workload Identity Federation) + a deployer account.
# No JSON key is ever created or stored in GitHub.
# Apply after: artifact-registry/, iam/, cloudrun/, load-balancer/.

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "app-github-pool" # "github-pool" is taken by the gcp-practice stack
  display_name              = "GitHub Actions"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  display_name                       = "GitHub OIDC"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  # Only tokens from this one repo are accepted
  attribute_condition = "assertion.repository == \"${var.github_repo}\""

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "deployer" {
  account_id   = "github-deployer"
  display_name = "GitHub Actions deployer"
}

# Let GitHub Actions runs from the repo log in as the deployer
resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}"
}

# Push images
resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  location   = data.terraform_remote_state.artifact_registry.outputs.location
  repository = data.terraform_remote_state.artifact_registry.outputs.repository_name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

# Deploy new Cloud Run revisions
resource "google_project_iam_member" "deployer_run" {
  project = var.project_id
  role    = "roles/run.developer"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

# Deploy revisions that run as the runtime account
resource "google_service_account_iam_member" "deployer_actas_runtime" {
  service_account_id = data.terraform_remote_state.iam.outputs.runtime_sa_name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}
