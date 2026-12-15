# Memorystore for Redis (similar to ElastiCache), private IP only.
# Apply after: vpc/.

resource "google_redis_instance" "cache" {
  name               = "app-redis"
  tier               = "BASIC" # Single node (cheapest)
  memory_size_gb     = 1
  region             = var.region
  redis_version      = "REDIS_7_0"
  authorized_network = data.terraform_remote_state.vpc.outputs.network_id
  connect_mode       = "PRIVATE_SERVICE_ACCESS"
}
