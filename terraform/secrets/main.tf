# Secret Manager: passwords live here, never in code.
# Cloud Run reads them at startup as env vars.
# Apply after: apis/.

# ---- Database password ----
resource "random_password" "db" {
  length  = 24
  special = false # Letters and numbers only (avoids escaping problems)
}

resource "google_secret_manager_secret" "db_password" {
  secret_id = "db-password"
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db.result
}

# ---- Kitchen PIN (staff page of the website) ----
resource "random_password" "kitchen_pin" {
  length  = 6
  special = false
  upper   = false
  lower   = false
  numeric = true
}

resource "google_secret_manager_secret" "kitchen_pin" {
  secret_id = "kitchen-pin"
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "kitchen_pin" {
  secret      = google_secret_manager_secret.kitchen_pin.id
  secret_data = random_password.kitchen_pin.result
}
