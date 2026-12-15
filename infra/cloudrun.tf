# Step 4: Cloud Run service attached to the VPC (Direct VPC egress).
# Terraform owns the config (env, secrets, scaling, network).
# GitHub Actions owns the container image — hence ignore_changes on image.

resource "google_artifact_registry_repository" "app" {
  repository_id = "app"
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "app" {
  name                = var.service_name
  location            = var.region
  deletion_protection = false

  # Only reachable through the load balancer, not via the *.run.app URL.
  ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  template {
    service_account = google_service_account.runtime.email

    scaling {
      min_instance_count = 0
      max_instance_count = 3
    }

    vpc_access {
      network_interfaces {
        network    = google_compute_network.vpc.name
        subnetwork = google_compute_subnetwork.app.name
      }
      egress = "PRIVATE_RANGES_ONLY"
    }

    containers {
      # Placeholder until the first CI/CD deploy replaces it.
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
        value = google_sql_database_instance.pg.private_ip_address
      }
      env {
        name  = "DB_NAME"
        value = google_sql_database.app.name
      }
      env {
        name  = "DB_USER"
        value = google_sql_user.app.name
      }
      env {
        name = "DB_PASS"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.db_password.secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "KITCHEN_PIN"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.kitchen_pin.secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "REDIS_HOST"
        value = google_redis_instance.cache.host
      }
      env {
        name  = "REDIS_PORT"
        value = tostring(google_redis_instance.cache.port)
      }
      env {
        name  = "GCS_BUCKET"
        value = google_storage_bucket.data.name
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
      scaling, # service-level scaling block the API fills in on its own
    ]
  }

  depends_on = [
    google_secret_manager_secret_iam_member.runtime_db_password,
    google_secret_manager_secret_version.db_password,
    google_secret_manager_secret_iam_member.runtime_kitchen_pin,
    google_secret_manager_secret_version.kitchen_pin,
  ]
}

# Public invoke is OK because ingress only accepts traffic from the LB.
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name
  location = google_cloud_run_v2_service.app.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
