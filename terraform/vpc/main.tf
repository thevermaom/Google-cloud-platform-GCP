# The private network. A GCP VPC is global; its subnets are regional.
# Apply after: apis/.

resource "google_compute_network" "vpc" {
  name                    = "app-vpc"
  auto_create_subnetworks = false # We create our own subnet below
}

# Subnet in Mumbai. Cloud Run attaches here (Direct VPC egress).
resource "google_compute_subnetwork" "app" {
  name                     = "app-subnet-${var.region}"
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true
}

# Private Services Access: an IP range Google uses to give Cloud SQL and Redis
# private addresses that our VPC can reach.
resource "google_compute_global_address" "psa" {
  name          = "psa-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.vpc.id
}

resource "google_service_networking_connection" "psa" {
  network                 = google_compute_network.vpc.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.psa.name]
  deletion_policy         = "ABANDON"
}
