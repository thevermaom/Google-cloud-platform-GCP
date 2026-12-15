# Secret names. Used by cloudrun/ (short name) and iam/ (full name).
output "db_password_secret_id" {
  value = google_secret_manager_secret.db_password.secret_id # "db-password"
}

output "kitchen_pin_secret_id" {
  value = google_secret_manager_secret.kitchen_pin.secret_id # "kitchen-pin"
}

output "db_password_secret" {
  value = google_secret_manager_secret.db_password.id # "projects/.../secrets/db-password"
}

output "kitchen_pin_secret" {
  value = google_secret_manager_secret.kitchen_pin.id # "projects/.../secrets/kitchen-pin"
}

# The password itself. Used by sql/ to create the database user.
output "db_password" {
  value     = random_password.db.result
  sensitive = true # Hidden in terminal output
}

# To see the PIN: terraform output -raw kitchen_pin
output "kitchen_pin" {
  value     = random_password.kitchen_pin.result
  sensitive = true
}
