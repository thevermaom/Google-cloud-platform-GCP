# outputs.tf: values other folders need (cloudrun/, github-actions/).

# The account's email address
output "runtime_sa_email" {
  value = google_service_account.runtime.email # Used by cloudrun/: which account to run as
}

# The account's full name: projects/.../serviceAccounts/cloudrun-runtime@...
output "runtime_sa_name" {
  value = google_service_account.runtime.name # Used by github-actions/: lets the deployer use this account
}
