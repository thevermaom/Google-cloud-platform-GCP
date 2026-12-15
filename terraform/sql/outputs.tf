# outputs.tf: values cloudrun/ needs (the app gets them as env vars).

# The server's private IP address
output "private_ip" {
  value = google_sql_database_instance.pg.private_ip_address # e.g. 10.80.0.3
}

# The database name
output "database_name" {
  value = google_sql_database.app.name # appdb
}

# The user name
output "user_name" {
  value = google_sql_user.app.name # app
}
