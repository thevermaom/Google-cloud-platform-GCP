# main.tf - STEP 6: the database, Cloud SQL for PostgreSQL (like AWS RDS).
# It has only a private IP, so only things inside our network can reach it.
# Takes about 10 minutes to create.

# A random ending for the name (a deleted Cloud SQL name can't be reused for a week)
resource "random_id" "suffix" {
  byte_length = 3 # 3 random bytes = 6 letters/digits, e.g. "f70665"
}

# The database server
resource "google_sql_database_instance" "pg" {
  name                = "app-pg-${random_id.suffix.hex}" # e.g. app-pg-f70665
  region              = var.region                       # Mumbai
  database_version    = "POSTGRES_16"                    # PostgreSQL version 16
  deletion_protection = false                            # Allow terraform destroy (turn on for real data)

  # The server's settings
  settings {
    edition           = "ENTERPRISE"  # Standard edition (cheaper than ENTERPRISE_PLUS)
    tier              = "db-f1-micro" # Smallest, cheapest machine size
    availability_type = "ZONAL"       # One zone only, no standby copy (cheaper)
    disk_size         = 10            # Disk size in GB

    # Network settings
    ip_configuration {
      ipv4_enabled    = false                                              # No public IP
      private_network = data.terraform_remote_state.vpc.outputs.network_id # Private IP inside our network (from vpc/)
    }
  }
}

# A database inside the server
resource "google_sql_database" "app" {
  name     = "appdb"                              # Database name
  instance = google_sql_database_instance.pg.name # Inside the server above
}

# The user the app logs in as
resource "google_sql_user" "app" {
  name     = "app"                                                   # User name
  instance = google_sql_database_instance.pg.name                    # On the server above
  password = data.terraform_remote_state.secrets.outputs.db_password # Password from secrets/
}
