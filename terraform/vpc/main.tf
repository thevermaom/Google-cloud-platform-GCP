# main.tf - STEP 2: the private network.
# In GCP a network (VPC) covers the whole world; a subnet is in one region.

# The network
resource "google_compute_network" "vpc" {
  name                    = "app-vpc" # Name shown in the console
  auto_create_subnetworks = false     # Don't make a subnet in every region; we make one below
}

# The subnet in Mumbai. Cloud Run connects to it.
resource "google_compute_subnetwork" "app" {
  name                     = "app-subnet-${var.region}"    # e.g. app-subnet-asia-south1
  ip_cidr_range            = var.subnet_cidr               # Its private IPs (from variables.tf)
  region                   = var.region                    # Mumbai
  network                  = google_compute_network.vpc.id # Belongs to the network above
  private_ip_google_access = true                          # Can reach Google APIs without a public IP
}

# A block of private IPs reserved for Google services (Cloud SQL, Redis)...
resource "google_compute_global_address" "psa" {
  name          = "psa-range"                   # Name shown in the console
  purpose       = "VPC_PEERING"                 # Used to connect Google services to our network
  address_type  = "INTERNAL"                    # Private, not reachable from the internet
  prefix_length = 16                            # Size of the block: 65,536 addresses
  network       = google_compute_network.vpc.id # Reserved inside our network
}

# ...and the link that connects that block to our network
resource "google_service_networking_connection" "psa" {
  network                 = google_compute_network.vpc.id            # Our network
  service                 = "servicenetworking.googleapis.com"       # Google's side of the link
  reserved_peering_ranges = [google_compute_global_address.psa.name] # Use the IP block above
  deletion_policy         = "ABANDON"                                # On delete, leave the link (Google removes it later)
}
