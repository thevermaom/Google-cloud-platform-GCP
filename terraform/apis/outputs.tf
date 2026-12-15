# List of the APIs switched on
output "enabled_apis" {
  value = sort([for s in google_project_service.apis : s.service])
}
