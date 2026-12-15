# Cloud SQL for PostgreSQL (similar to RDS), private IP only.
# Apply after: vpc/, secrets/.

# Cloud SQL names can't be reused for about a week after a delete, so add a suffix.
resource "random_id" "suffix" {
  byte_length = 3
}

resource "google_sql_database_instance" "pg" {
  name                = "app-pg-${random_id.suffix.hex}"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = false

  settings {
    edition           = "ENTERPRISE"
    tier              = "db-f1-micro" # Smallest (cheapest) machine
    availability_type = "ZONAL"
    disk_size         = 10

    ip_configuration {
      ipv4_enabled    = false # No public IP
      private_network = data.terraform_remote_state.vpc.outputs.network_id
    }
  }
}

resource "google_sql_database" "app" {
  name     = "appdb"
  instance = google_sql_database_instance.pg.name
}

resource "google_sql_user" "app" {
  name     = "app"
  instance = google_sql_database_instance.pg.name
  password = data.terraform_remote_state.secrets.outputs.db_password
}
