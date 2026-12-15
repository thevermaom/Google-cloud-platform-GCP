# outputs.tf: values cloudrun/ needs (the app gets them as env vars).

# Redis private IP address
output "host" {
  value = google_redis_instance.cache.host # e.g. 10.80.107.211
}

# Redis port
output "port" {
  value = google_redis_instance.cache.port # 6379
}
