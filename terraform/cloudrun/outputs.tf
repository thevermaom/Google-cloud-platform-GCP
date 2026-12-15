output "service_name" {
  value = google_cloud_run_v2_service.app.name
}

output "location" {
  value = google_cloud_run_v2_service.app.location
}

output "run_app_url" {
  description = "Direct URL: returns 404 because ingress is load-balancer only"
  value       = google_cloud_run_v2_service.app.uri
}
