# Short names (used by Cloud Run env vars)
output "db_password_secret_id" {
  value = google_secret_manager_secret.db_password.secret_id
}

output "kitchen_pin_secret_id" {
  value = google_secret_manager_secret.kitchen_pin.secret_id
}

# Full resource names (used by IAM bindings)
output "db_password_secret" {
  value = google_secret_manager_secret.db_password.id
}

output "kitchen_pin_secret" {
  value = google_secret_manager_secret.kitchen_pin.id
}

# Values (sql/ needs the DB password to create the user)
output "db_password" {
  value     = random_password.db.result
  sensitive = true
}

# Show with: terraform output -raw kitchen_pin
output "kitchen_pin" {
  value     = random_password.kitchen_pin.result
  sensitive = true
}
