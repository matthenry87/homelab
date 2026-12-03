output "zone_id" {
  description = "Zone ID, handy for curl/API calls."
  value       = local.zone_id
}

output "tunnel_target" {
  description = "What every published hostname CNAMEs to."
  value       = local.tunnel_target
}

output "published_hostnames" {
  description = "Public hostname -> origin service, as cloudflared sees it."
  value       = { for name, app in var.public_apps : "${name}.${var.zone_name}" => app.service }
}
