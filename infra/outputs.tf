output "lb_ip" {
  value = google_compute_global_address.lb.address
}

output "app_url_http" {
  value = "http://${local.domain}"
}

output "app_url_https" {
  value = "https://${local.domain} (works once the managed cert is ACTIVE)"
}

output "cloud_sql_private_ip" {
  value = google_sql_database_instance.pg.private_ip_address
}

output "redis_host" {
  value = google_redis_instance.cache.host
}

output "kitchen_pin" {
  description = "PIN for the Kitchen tab. Show with: terraform output -raw kitchen_pin"
  value       = random_password.kitchen_pin.result
  sensitive   = true
}

output "bucket" {
  value = google_storage_bucket.data.name
}

# Copy these into GitHub -> Settings -> Secrets and variables -> Actions -> Variables
output "github_actions_variables" {
  value = {
    GCP_PROJECT_ID    = var.project_id
    GCP_REGION        = var.region
    CLOUD_RUN_SERVICE = google_cloud_run_v2_service.app.name
    AR_REPO           = google_artifact_registry_repository.app.repository_id
    WIF_PROVIDER      = google_iam_workload_identity_pool_provider.github.name
    DEPLOYER_SA       = google_service_account.deployer.email
    APP_URL           = "http://${local.domain}"
  }
}
