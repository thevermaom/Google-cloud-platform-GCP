# Used by cloudrun/ (which account to run as)
output "runtime_sa_email" {
  value = google_service_account.runtime.email
}

# Used by github-actions/ (so the deployer may deploy as this account)
output "runtime_sa_name" {
  value = google_service_account.runtime.name
}
