# Step 6: Cloud SQL (Postgres), Memorystore (Redis), GCS bucket.

resource "random_id" "suffix" {
  byte_length = 3
}

# ---------- Cloud SQL (≈ RDS) ----------
resource "random_password" "db" {
  length  = 24
  special = false
}

resource "google_sql_database_instance" "pg" {
  # Cloud SQL names can't be reused for ~1 week after delete, hence the suffix.
  name                = "app-pg-${random_id.suffix.hex}"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = false

  settings {
    edition           = "ENTERPRISE"
    tier              = "db-f1-micro"
    availability_type = "ZONAL"
    disk_size         = 10

    ip_configuration {
      ipv4_enabled    = false # no public IP
      private_network = google_compute_network.vpc.id
    }
  }

  depends_on = [google_service_networking_connection.psa]
}

resource "google_sql_database" "app" {
  name     = "appdb"
  instance = google_sql_database_instance.pg.name
}

resource "google_sql_user" "app" {
  name     = "app"
  instance = google_sql_database_instance.pg.name
  password = random_password.db.result
}

resource "google_secret_manager_secret" "db_password" {
  secret_id = "db-password"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db.result
}

# ---------- Kitchen PIN for the restaurant staff page ----------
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
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "kitchen_pin" {
  secret      = google_secret_manager_secret.kitchen_pin.id
  secret_data = random_password.kitchen_pin.result
}

# ---------- Memorystore (≈ ElastiCache Redis) ----------
resource "google_redis_instance" "cache" {
  name               = "app-redis"
  tier               = "BASIC"
  memory_size_gb     = 1
  region             = var.region
  redis_version      = "REDIS_7_0"
  authorized_network = google_compute_network.vpc.id
  connect_mode       = "PRIVATE_SERVICE_ACCESS"

  depends_on = [google_service_networking_connection.psa]
}

# ---------- GCS bucket (≈ S3) ----------
resource "google_storage_bucket" "data" {
  name                        = "${var.project_id}-app-data"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  depends_on = [google_project_service.apis]
}
