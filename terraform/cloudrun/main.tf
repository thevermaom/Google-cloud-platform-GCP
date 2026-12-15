# The Cloud Run service (similar to ECS), attached to the VPC.
# Terraform owns its settings (env vars, secrets, network, scaling).
# GitHub Actions owns the container image, so Terraform ignores image changes.
# Apply after: vpc/, bucket/, secrets/, sql/, redis/, iam/.

locals {
  vpc     = data.terraform_remote_state.vpc.outputs
  sql     = data.terraform_remote_state.sql.outputs
  redis   = data.terraform_remote_state.redis.outputs
  secrets = data.terraform_remote_state.secrets.outputs
}

resource "google_cloud_run_v2_service" "app" {
  name                = var.service_name
  location            = var.region
  deletion_protection = false

  # Only reachable through the load balancer, not via the *.run.app URL
  ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  template {
    service_account = data.terraform_remote_state.iam.outputs.runtime_sa_email

    scaling {
      min_instance_count = 0 # Scale to zero when nobody visits
      max_instance_count = 3
    }

    # Direct VPC egress: private traffic (SQL, Redis) goes through our subnet
    vpc_access {
      network_interfaces {
        network    = local.vpc.network_name
        subnetwork = local.vpc.subnet_name
      }
      egress = "PRIVATE_RANGES_ONLY"
    }

    containers {
      # Placeholder until the first GitHub Actions deploy replaces it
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

      env {
        name  = "DB_HOST"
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
        name = "DB_PASS"
        value_source {
          secret_key_ref {
            secret  = local.secrets.db_password_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "KITCHEN_PIN"
        value_source {
          secret_key_ref {
            secret  = local.secrets.kitchen_pin_secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "REDIS_HOST"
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
      template[0].containers[0].image, # Deployed by GitHub Actions
      client,
      client_version,
      scaling, # Service-level scaling block the API fills in on its own
    ]
  }
}

# Anyone may call the service: ingress already limits traffic to the load balancer
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name
  location = google_cloud_run_v2_service.app.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
