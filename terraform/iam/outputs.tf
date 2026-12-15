output "runtime_sa_email" {
  value = google_service_account.runtime.email
}

# Full resource name (github-actions/ uses it to let the deployer "act as" this account)
output "runtime_sa_name" {
  value = google_service_account.runtime.name
}
