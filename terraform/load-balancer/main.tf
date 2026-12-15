# main.tf - STEP 10: the load balancer, the website's public front door.
#
# How a visitor reaches the app:
#   IP address -> forwarding rule (port 80 or 443) -> proxy -> URL map -> backend -> NEG -> Cloud Run

# 1. A fixed public IP address
resource "google_compute_global_address" "lb" {
  name = "app-lb-ip" # Name shown in the console
}

# The website's address. Without your own domain we use <IP>.nip.io,
# a free public DNS name that always points to the IP inside it.
locals {
  domain = var.domain != "" ? var.domain : "${google_compute_global_address.lb.address}.nip.io" # If a domain is set use it, else <IP>.nip.io
}

# 2. NEG ("network endpoint group"): points the load balancer at our Cloud Run service
resource "google_compute_region_network_endpoint_group" "run" {
  name                  = "app-run-neg" # Name shown in the console
  region                = var.region    # Same region as Cloud Run
  network_endpoint_type = "SERVERLESS"  # Points at a serverless service (Cloud Run)

  # Which Cloud Run service
  cloud_run {
    service = data.terraform_remote_state.cloudrun.outputs.service_name # backoffice (from cloudrun/)
  }
}

# 3. Backend: the group of places traffic can go (here, just the NEG)
resource "google_compute_backend_service" "app" {
  name                  = "app-backend"      # Name shown in the console
  load_balancing_scheme = "EXTERNAL_MANAGED" # Public load balancer (Google's newer kind)
  protocol              = "HTTP"             # Talks HTTP to Cloud Run

  # Where traffic goes
  backend {
    group = google_compute_region_network_endpoint_group.run.id # The NEG above
  }
}

# 4. URL map: which backend gets which URL (here, every URL goes to one backend)
resource "google_compute_url_map" "app" {
  name            = "app-url-map"                         # Name shown in the console
  default_service = google_compute_backend_service.app.id # Everything goes to the backend above
}

# 5a. HTTP (port 80): a proxy...
resource "google_compute_target_http_proxy" "app" {
  name    = "app-http-proxy"              # Name shown in the console
  url_map = google_compute_url_map.app.id # Uses the URL map above
}

# ...and a forwarding rule: "traffic to IP:80 goes to the HTTP proxy"
resource "google_compute_global_forwarding_rule" "http" {
  name                  = "app-http"                              # Name shown in the console
  load_balancing_scheme = "EXTERNAL_MANAGED"                      # Public load balancer
  ip_address            = google_compute_global_address.lb.id     # The IP from step 1
  port_range            = "80"                                    # HTTP port
  target                = google_compute_target_http_proxy.app.id # Send it to the HTTP proxy
}

# 5b. HTTPS (port 443): a free certificate from Google...
resource "google_compute_managed_ssl_certificate" "app" {
  name = "app-cert-${substr(md5(local.domain), 0, 6)}" # Name includes a short code from the domain, so it changes if the domain changes

  # Google creates and renews the certificate for us
  managed {
    domains = [local.domain] # The website address it is for
  }

  # On a domain change, make the new certificate before removing the old one
  lifecycle {
    create_before_destroy = true
  }
}

# ...a proxy that uses the certificate...
resource "google_compute_target_https_proxy" "app" {
  name             = "app-https-proxy"                               # Name shown in the console
  url_map          = google_compute_url_map.app.id                   # Uses the URL map above
  ssl_certificates = [google_compute_managed_ssl_certificate.app.id] # Uses the certificate above
}

# ...and a forwarding rule: "traffic to IP:443 goes to the HTTPS proxy"
resource "google_compute_global_forwarding_rule" "https" {
  name                  = "app-https"                              # Name shown in the console
  load_balancing_scheme = "EXTERNAL_MANAGED"                       # Public load balancer
  ip_address            = google_compute_global_address.lb.id      # The IP from step 1
  port_range            = "443"                                    # HTTPS port
  target                = google_compute_target_https_proxy.app.id # Send it to the HTTPS proxy
}
