# Used by load-balancer/ and github-actions/
output "service_name" {
  value = google_cloud_run_v2_service.app.name
}
