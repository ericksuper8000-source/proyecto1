output "owned_server_id" {
  description = "ID of the adopted Hetzner server (read-only verification)."
  value       = data.hcloud_server.owned.id
}

output "owned_server_name" {
  description = "Name of the adopted Hetzner server."
  value       = data.hcloud_server.owned.name
}

output "owned_server_status" {
  description = "Live status of the adopted Hetzner server."
  value       = data.hcloud_server.owned.status
}
