# outputs.tf: values other folders need (sql/, iam/, cloudrun/).

# Short name of the password box: "db-password"
output "db_password_secret_id" {
  value = google_secret_manager_secret.db_password.secret_id # Used by cloudrun/
}

# Short name of the PIN box: "kitchen-pin"
output "kitchen_pin_secret_id" {
  value = google_secret_manager_secret.kitchen_pin.secret_id # Used by cloudrun/
}

# Full name of the password box: "projects/.../secrets/db-password"
output "db_password_secret" {
  value = google_secret_manager_secret.db_password.id # Used by iam/
}

# Full name of the PIN box: "projects/.../secrets/kitchen-pin"
output "kitchen_pin_secret" {
  value = google_secret_manager_secret.kitchen_pin.id # Used by iam/
}

# The database password itself
output "db_password" {
  value     = random_password.db.result # Used by sql/ to create the database user
  sensitive = true                      # Hidden when Terraform prints outputs
}

# The kitchen PIN. To see it: terraform output -raw kitchen_pin
output "kitchen_pin" {
  value     = random_password.kitchen_pin.result # The 6-digit PIN
  sensitive = true                               # Hidden when Terraform prints outputs
}
