output "wif_provider" {
  value = google_iam_workload_identity_pool_provider.github.name
}

output "deployer_sa" {
  value = google_service_account.deployer.email
}

# Copy into GitHub -> Settings -> Secrets and variables -> Actions -> Variables
output "github_actions_variables" {
  value = {
    GCP_PROJECT_ID    = var.project_id
    GCP_REGION        = var.region
    CLOUD_RUN_SERVICE = data.terraform_remote_state.cloudrun.outputs.service_name
    AR_REPO           = data.terraform_remote_state.artifact_registry.outputs.repository_id
    WIF_PROVIDER      = google_iam_workload_identity_pool_provider.github.name
    DEPLOYER_SA       = google_service_account.deployer.email
    APP_URL           = data.terraform_remote_state.load_balancer.outputs.app_url_http
  }
}
