# outputs.tf: values other folders need (sql/, redis/, cloudrun/).

# Full ID of the network, e.g. projects/.../global/networks/app-vpc
output "network_id" {
  value = google_compute_network.vpc.id # Used by sql/ and redis/
}

# Short name of the network: app-vpc
output "network_name" {
  value = google_compute_network.vpc.name # Used by cloudrun/
}

# Short name of the subnet: app-subnet-asia-south1
output "subnet_name" {
  value = google_compute_subnetwork.app.name # Used by cloudrun/
}
