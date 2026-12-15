# Used by cloudrun/ (passed to the app as env vars)
output "host" {
  value = google_redis_instance.cache.host
}

output "port" {
  value = google_redis_instance.cache.port
}
