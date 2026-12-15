# main.tf - STEP 5: passwords, kept in Secret Manager (never in code or GitHub).
# Cloud Run reads them when it starts.

# ---------- Database password ----------

# Make a random password
resource "random_password" "db" {
  length  = 24    # 24 characters long
  special = false # Letters and numbers only (no symbols that might need escaping)
}

# A secret is a named box...
resource "google_secret_manager_secret" "db_password" {
  secret_id = "db-password" # The box's name

  # Where Google keeps copies of it
  replication {
    auto {} # Let Google decide
  }
}

# ...and this puts the password inside the box
resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id # Which box
  secret_data = random_password.db.result                   # What goes in it: the random password above
}

# ---------- Kitchen PIN (for restaurant staff on the website) ----------

# Make a random PIN
resource "random_password" "kitchen_pin" {
  length  = 6     # 6 characters long
  special = false # No symbols
  upper   = false # No capital letters
  lower   = false # No small letters
  numeric = true  # Digits only, so it's a 6-digit PIN
}

# The box for the PIN
resource "google_secret_manager_secret" "kitchen_pin" {
  secret_id = "kitchen-pin" # The box's name

  # Where Google keeps copies of it
  replication {
    auto {} # Let Google decide
  }
}

# Put the PIN inside the box
resource "google_secret_manager_secret_version" "kitchen_pin" {
  secret      = google_secret_manager_secret.kitchen_pin.id # Which box
  secret_data = random_password.kitchen_pin.result          # What goes in it: the random PIN above
}
