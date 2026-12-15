# outputs.tf: values other folders need (load-balancer/, github-actions/).

# The service's name
output "service_name" {
  value = google_cloud_run_v2_service.app.name # backoffice
}
