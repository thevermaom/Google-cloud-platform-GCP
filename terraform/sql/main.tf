# STEP 6. The database: Cloud SQL for PostgreSQL (like AWS RDS).
# It has only a private IP, so only things inside our network can reach it.
# Takes about 10 minutes to create.

# A random ending for the name (a deleted Cloud SQL name can't be reused for a week)
resource "random_id" "suffix" {
  byte_length = 3 # e.g. "f70665"
}

# The database server
resource "google_sql_database_instance" "pg" {
  name                = "app-pg-${random_id.suffix.hex}"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = false # Allow terraform destroy (turn on for real production data)

  settings {
    edition           = "ENTERPRISE"
    tier              = "db-f1-micro" # Smallest, cheapest machine
    availability_type = "ZONAL"       # One zone (no standby copy)
    disk_size         = 10            # GB

    ip_configuration {
      ipv4_enabled    = false                                              # No public IP
      private_network = data.terraform_remote_state.vpc.outputs.network_id # Private IP in our network
    }
  }
}

# A database inside the server
resource "google_sql_database" "app" {
  name     = "appdb"
  instance = google_sql_database_instance.pg.name
}

# The user the app logs in as, with the password from secrets/
resource "google_sql_user" "app" {
  name     = "app"
  instance = google_sql_database_instance.pg.name
  password = data.terraform_remote_state.secrets.outputs.db_password
}
