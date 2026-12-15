# STEP 7. Redis: very fast in-memory storage (like AWS ElastiCache).
# The app keeps the menu here for 60 seconds, and counts popular dishes.
# Private IP only. Takes about 10 minutes to create.

resource "google_redis_instance" "cache" {
  name               = "app-redis"
  tier               = "BASIC" # One machine, no backup copy (cheapest)
  memory_size_gb     = 1
  region             = var.region
  redis_version      = "REDIS_7_0"
  authorized_network = data.terraform_remote_state.vpc.outputs.network_id # Only our network can connect
  connect_mode       = "PRIVATE_SERVICE_ACCESS"                           # Uses the private IP block from vpc/
}
