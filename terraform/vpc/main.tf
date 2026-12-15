# STEP 2. The private network.
# In GCP a network (VPC) covers the whole world; a subnet is in one region.

# The network
resource "google_compute_network" "vpc" {
  name                    = "app-vpc"
  auto_create_subnetworks = false # Don't make a subnet in every region; we make one below
}

# The subnet in Mumbai. Cloud Run connects to it.
resource "google_compute_subnetwork" "app" {
  name                     = "app-subnet-${var.region}"
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true # Lets machines reach Google APIs without a public IP
}

# A block of private IPs reserved for Google services (Cloud SQL, Redis)...
resource "google_compute_global_address" "psa" {
  name          = "psa-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16 # 65,536 addresses
  network       = google_compute_network.vpc.id
}

# ...and the link that connects that block to our network
resource "google_service_networking_connection" "psa" {
  network                 = google_compute_network.vpc.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.psa.name]
  deletion_policy         = "ABANDON" # On delete, leave the link (Google removes it with the services)
}
