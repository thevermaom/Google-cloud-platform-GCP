output "network_id" {
  value = google_compute_network.vpc.id
}

output "network_name" {
  value = google_compute_network.vpc.name
}

output "subnet_name" {
  value = google_compute_subnetwork.app.name
}

output "subnet_cidr" {
  value = google_compute_subnetwork.app.ip_cidr_range
}

# Cloud SQL and Redis need this peering to exist before they are created.
output "psa_connection" {
  value = google_service_networking_connection.psa.id
}
