# STEP 5. Passwords, kept in Secret Manager (never in code or GitHub).
# Cloud Run reads them when it starts.

# ---- Database password ----

# Make a random 24-character password
resource "random_password" "db" {
  length  = 24
  special = false # Letters and numbers only
}

# A secret is a named box...
resource "google_secret_manager_secret" "db_password" {
  secret_id = "db-password"
  replication {
    auto {} # Google decides where to keep copies
  }
}

# ...and this puts the password inside it
resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db.result
}

# ---- Kitchen PIN (for restaurant staff on the website) ----

# Make a random 6-digit PIN
resource "random_password" "kitchen_pin" {
  length  = 6
  special = false
  upper   = false
  lower   = false
  numeric = true # Digits only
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
