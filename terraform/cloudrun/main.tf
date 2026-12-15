# STEP 9. Cloud Run: runs the app's container (like AWS ECS / Fargate).
#
# Who changes what:
#   - Terraform (this file) sets the settings: network, env vars, passwords, scaling.
#   - GitHub Actions sets the container image on every deploy.
#   So Terraform is told to ignore the image (see "lifecycle" at the bottom).

# Short names for values from other folders
locals {
  vpc     = data.terraform_remote_state.vpc.outputs
  sql     = data.terraform_remote_state.sql.outputs
  redis   = data.terraform_remote_state.redis.outputs
  secrets = data.terraform_remote_state.secrets.outputs
}

resource "google_cloud_run_v2_service" "app" {
  name                = var.service_name
  location            = var.region
  deletion_protection = false # Allow terraform destroy

  # Only the load balancer may send traffic here (the direct *.run.app URL is blocked)
  ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  template {
    service_account = data.terraform_remote_state.iam.outputs.runtime_sa_email # Runs as the account from iam/

    scaling {
      min_instance_count = 0 # No visitors = no containers = no cost
      max_instance_count = 3 # At most 3 copies when busy
    }

    # Connect to our private network, so the app can reach Cloud SQL and Redis
    vpc_access {
      network_interfaces {
        network    = local.vpc.network_name
        subnetwork = local.vpc.subnet_name
      }
      egress = "PRIVATE_RANGES_ONLY" # Only private traffic goes through the network
    }

    containers {
      # A "hello" placeholder. GitHub Actions replaces it with our app.
      image = "us-docker.pkg.dev/cloudrun/container/hello"

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      # Settings the app reads (env vars)
      env {
        name  = "DB_HOST" # Database private IP
        value = local.sql.private_ip
      }
      env {
        name  = "DB_NAME"
        value = local.sql.database_name
      }
      env {
        name  = "DB_USER"
        value = local.sql.user_name
      }
      env {
        name = "DB_PASS" # Read from Secret Manager when the container starts
        value_source {
          secret_key_ref {
            secret  = local.secrets.db_password_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "KITCHEN_PIN" # Read from Secret Manager when the container starts
        value_source {
          secret_key_ref {
            secret  = local.secrets.kitchen_pin_secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "REDIS_HOST" # Redis private IP
        value = local.redis.host
      }
      env {
        name  = "REDIS_PORT"
        value = tostring(local.redis.port)
      }
      env {
        name  = "GCS_BUCKET"
        value = data.terraform_remote_state.bucket.outputs.bucket_name
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image, # Set by GitHub Actions, not Terraform
      client,                          # Filled in by gcloud on deploy
      client_version,                  # Filled in by gcloud on deploy
      scaling,                         # Filled in by Google on its own
    ]
  }
}

# Allow anyone to open the website.
# Safe because "ingress" above only lets traffic in through the load balancer.
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name
  location = google_cloud_run_v2_service.app.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
