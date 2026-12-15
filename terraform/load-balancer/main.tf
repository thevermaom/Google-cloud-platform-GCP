# STEP 10. The load balancer: the website's public front door.
#
# How a visitor reaches the app:
#   IP address -> forwarding rule (port 80 or 443) -> proxy -> URL map -> backend -> NEG -> Cloud Run

# 1. A fixed public IP address
resource "google_compute_global_address" "lb" {
  name = "app-lb-ip"
}

# The website's address. Without your own domain we use <IP>.nip.io,
# a free public DNS name that always points to the IP inside it.
locals {
  domain = var.domain != "" ? var.domain : "${google_compute_global_address.lb.address}.nip.io"
}

# 2. NEG ("network endpoint group"): points the load balancer at our Cloud Run service
resource "google_compute_region_network_endpoint_group" "run" {
  name                  = "app-run-neg"
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run {
    service = data.terraform_remote_state.cloudrun.outputs.service_name
  }
}

# 3. Backend: the group of places traffic can go (here, just the NEG)
resource "google_compute_backend_service" "app" {
  name                  = "app-backend"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTP"

  backend {
    group = google_compute_region_network_endpoint_group.run.id
  }
}

# 4. URL map: which backend gets which URL (here, everything goes to one backend)
resource "google_compute_url_map" "app" {
  name            = "app-url-map"
  default_service = google_compute_backend_service.app.id
}

# 5a. HTTP (port 80): proxy + forwarding rule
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

# 5b. HTTPS (port 443): a free certificate from Google + proxy + forwarding rule
resource "google_compute_managed_ssl_certificate" "app" {
  name = "app-cert-${substr(md5(local.domain), 0, 6)}" # Name changes if the domain changes
  managed {
    domains = [local.domain]
  }
  lifecycle {
    create_before_destroy = true # On a domain change, make the new certificate before removing the old one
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
