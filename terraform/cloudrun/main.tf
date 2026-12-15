# main.tf - STEP 9: Cloud Run runs the app's container (like AWS ECS / Fargate).
#
# Who changes what:
#   - Terraform (this file) sets the settings: network, env vars, passwords, scaling.
#   - GitHub Actions sets the container image on every deploy.
#   So Terraform is told to ignore the image (see "lifecycle" at the bottom).

# Short names for values from other folders, so the lines below stay short
locals {
  vpc     = data.terraform_remote_state.vpc.outputs     # Values from vpc/
  sql     = data.terraform_remote_state.sql.outputs     # Values from sql/
  redis   = data.terraform_remote_state.redis.outputs   # Values from redis/
  secrets = data.terraform_remote_state.secrets.outputs # Values from secrets/
}

# The Cloud Run service
resource "google_cloud_run_v2_service" "app" {
  name                = var.service_name # "backoffice" (from variables.tf)
  location            = var.region       # Mumbai
  deletion_protection = false            # Allow terraform destroy

  # Only the load balancer may send traffic here (the direct *.run.app URL is blocked)
  ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  # What each copy of the app looks like
  template {
    service_account = data.terraform_remote_state.iam.outputs.runtime_sa_email # Runs as the account from iam/

    # How many copies of the app may run
    scaling {
      min_instance_count = 0 # No visitors = no copies = no cost
      max_instance_count = 3 # At most 3 copies when busy
    }

    # Connect to our private network, so the app can reach Cloud SQL and Redis
    vpc_access {
      network_interfaces {
        network    = local.vpc.network_name # app-vpc
        subnetwork = local.vpc.subnet_name  # app-subnet-asia-south1
      }
      egress = "PRIVATE_RANGES_ONLY" # Only traffic to private IPs goes through our network
    }

    # The app's container
    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello" # A "hello" placeholder. GitHub Actions replaces it with our app.

      # The port the app listens on
      ports {
        container_port = 8080 # Cloud Run sends traffic to port 8080
      }

      # How much computer power each copy gets
      resources {
        limits = {
          cpu    = "1"     # 1 CPU
          memory = "512Mi" # 512 MB of memory
        }
      }

      # Settings the app reads when it starts (environment variables)
      env {
        name  = "DB_HOST"            # Database address
        value = local.sql.private_ip # Private IP from sql/
      }
      env {
        name  = "DB_NAME"               # Database name
        value = local.sql.database_name # From sql/
      }
      env {
        name  = "DB_USER"           # Database user
        value = local.sql.user_name # From sql/
      }
      env {
        name = "DB_PASS" # Database password
        value_source {
          secret_key_ref {
            secret  = local.secrets.db_password_secret_id # Read from Secret Manager (secrets/) when the app starts
            version = "latest"                            # Always the newest password
          }
        }
      }
      env {
        name = "KITCHEN_PIN" # PIN for the staff page
        value_source {
          secret_key_ref {
            secret  = local.secrets.kitchen_pin_secret_id # Read from Secret Manager (secrets/) when the app starts
            version = "latest"                            # Always the newest PIN
          }
        }
      }
      env {
        name  = "REDIS_HOST"     # Redis address
        value = local.redis.host # Private IP from redis/
      }
      env {
        name  = "REDIS_PORT"               # Redis port
        value = tostring(local.redis.port) # From redis/ (env vars must be text)
      }
      env {
        name  = "GCS_BUCKET"                                           # Bucket for receipts
        value = data.terraform_remote_state.bucket.outputs.bucket_name # From bucket/
      }
    }
  }

  # Settings Terraform should NOT change back
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image, # The image: set by GitHub Actions
      client,                          # Filled in by gcloud on every deploy
      client_version,                  # Filled in by gcloud on every deploy
      scaling,                         # Filled in by Google on its own
    ]
  }
}

# Allow anyone to open the website.
# Safe because "ingress" above only lets traffic in through the load balancer.
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name     # Which service
  location = google_cloud_run_v2_service.app.location # Its region
  role     = "roles/run.invoker"                      # Permission: call (open) the service
  member   = "allUsers"                               # Who gets it: everyone
}
