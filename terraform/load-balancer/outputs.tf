output "lb_ip" {
  value = google_compute_global_address.lb.address
}

# The website address (also used by github-actions/)
output "app_url_http" {
  value = "http://${local.domain}"
}

output "app_url_https" {
  value = "https://${local.domain}"
}
