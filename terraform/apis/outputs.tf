# outputs.tf: values this folder shares.

# The list of services that are switched on
output "enabled_apis" {
  value = sort([for s in google_project_service.apis : s.service]) # Every service name, in A-Z order
}
