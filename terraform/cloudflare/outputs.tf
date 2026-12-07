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

output "access_protected" {
  description = "Hostnames behind a Cloudflare Access OTP gate."
  value       = sort([for name, app in local.access_apps : "${name}.${var.zone_name}"])
}

output "access_unprotected" {
  description = <<-EOT
    Hostnames reachable from the public internet with only the app's own login
    in front of them. Everything here is a deliberate `access = false`; if a
    name you did not expect shows up, that is the finding.
  EOT
  value       = sort([for name, app in var.public_apps : "${name}.${var.zone_name}" if !app.access])
}

output "access_bypassed_paths" {
  description = <<-EOT
    Paths on otherwise-protected hostnames that skip Access for everyone, so
    only the app's own auth guards them. Same rule as access_unprotected: an
    entry you did not expect is the finding.
  EOT
  value       = sort(flatten([for name, app in local.bypass_path_apps : [for p in app.access_bypass_paths : "${name}.${var.zone_name}${p}"]]))
}
