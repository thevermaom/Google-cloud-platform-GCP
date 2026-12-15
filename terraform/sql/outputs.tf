output "instance_name" {
  value = google_sql_database_instance.pg.name
}

output "private_ip" {
  value = google_sql_database_instance.pg.private_ip_address
}

output "database_name" {
  value = google_sql_database.app.name
}

output "user_name" {
  value = google_sql_user.app.name
}
