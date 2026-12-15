# outputs.tf: the values GitHub Actions needs.
# Copy them into GitHub: repo -> Settings -> Secrets and variables -> Actions -> Variables

output "github_actions_variables" {
  value = {
    GCP_PROJECT_ID    = var.project_id                                                      # The project
    GCP_REGION        = var.region                                                          # The region
    CLOUD_RUN_SERVICE = data.terraform_remote_state.cloudrun.outputs.service_name           # The Cloud Run service (from cloudrun/)
    AR_REPO           = data.terraform_remote_state.artifact_registry.outputs.repository_id # The image repository (from artifact-registry/)
    WIF_PROVIDER      = google_iam_workload_identity_pool_provider.github.name              # The GitHub login provider (above)
    DEPLOYER_SA       = google_service_account.deployer.email                               # The deployer account (above)
    APP_URL           = data.terraform_remote_state.load_balancer.outputs.app_url_http      # The website (from load-balancer/), tested after each deploy
  }
}
