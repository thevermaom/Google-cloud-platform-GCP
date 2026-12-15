# Global external HTTP(S) load balancer in front of Cloud Run.
# Path: static IP -> forwarding rule -> proxy -> URL map -> backend -> serverless NEG -> Cloud Run
# Apply after: cloudrun/.

resource "google_compute_global_address" "lb" {
  name = "app-lb-ip"
}

locals {
  # No domain of your own? <ip>.nip.io resolves to <ip> through public DNS.
  domain = var.domain != "" ? var.domain : "${google_compute_global_address.lb.address}.nip.io"
}

# Serverless NEG: tells the load balancer "send traffic to this Cloud Run service"
resource "google_compute_region_network_endpoint_group" "run" {
  name                  = "app-run-neg"
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run {
    service = data.terraform_remote_state.cloudrun.outputs.service_name
  }
}

resource "google_compute_backend_service" "app" {
  name                  = "app-backend"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTP"

  backend {
    group = google_compute_region_network_endpoint_group.run.id
  }
}

resource "google_compute_url_map" "app" {
  name            = "app-url-map"
  default_service = google_compute_backend_service.app.id
}

# ---- HTTP :80 ----
resource "google_compute_target_http_proxy" "app" {
  name    = "app-http-proxy"
  url_map = google_compute_url_map.app.id
}

resource "google_compute_global_forwarding_rule" "http" {
  name                  = "app-http"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.lb.id
  port_range            = "80"
  target                = google_compute_target_http_proxy.app.id
}

# ---- HTTPS :443 with a Google-managed certificate ----
resource "google_compute_managed_ssl_certificate" "app" {
  name = "app-cert-${substr(md5(local.domain), 0, 6)}"
  managed {
    domains = [local.domain]
  }
  lifecycle {
    create_before_destroy = true
  }
}

resource "google_compute_target_https_proxy" "app" {
  name             = "app-https-proxy"
  url_map          = google_compute_url_map.app.id
  ssl_certificates = [google_compute_managed_ssl_certificate.app.id]
}

resource "google_compute_global_forwarding_rule" "https" {
  name                  = "app-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.lb.id
  port_range            = "443"
  target                = google_compute_target_https_proxy.app.id
}
