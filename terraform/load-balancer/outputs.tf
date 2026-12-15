# outputs.tf: the website's addresses.

# The public IP address
output "lb_ip" {
  value = google_compute_global_address.lb.address # 136.68.160.178
}

# The website address with http:// (also used by github-actions/)
output "app_url_http" {
  value = "http://${local.domain}" # http://136.68.160.178.nip.io
}

# The website address with https://
output "app_url_https" {
  value = "https://${local.domain}" # https://136.68.160.178.nip.io
}
