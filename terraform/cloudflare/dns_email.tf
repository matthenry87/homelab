# Cloudflare Email Routing records for matthenry87.com, imported as they stand.
#
# Email Routing writes these records itself when you enable/disable it or rotate
# DKIM in the dashboard. They are here so the zone is fully declared and nothing
# drifts silently - but if a `terraform plan` ever wants to change one of them,
# look at the dashboard before applying: that diff means Cloudflare changed it,
# not you, and MX/SPF/DKIM churn is how mail quietly stops being delivered.

resource "cloudflare_dns_record" "mx" {
  for_each = {
    route1 = { content = "route1.mx.cloudflare.net", priority = 39 }
    route2 = { content = "route2.mx.cloudflare.net", priority = 7 }
    route3 = { content = "route3.mx.cloudflare.net", priority = 52 }
  }

  zone_id  = local.zone_id
  name     = var.zone_name
  type     = "MX"
  content  = each.value.content
  priority = each.value.priority
  ttl      = 1
  proxied  = false
}

resource "cloudflare_dns_record" "spf" {
  zone_id = local.zone_id
  name    = var.zone_name
  type    = "TXT"
  content = "\"v=spf1 include:_spf.mx.cloudflare.net ~all\""
  ttl     = 1
  proxied = false
}

resource "cloudflare_dns_record" "dkim" {
  zone_id = local.zone_id
  name    = "cf2024-1._domainkey.${var.zone_name}"
  type    = "TXT"
  content = "\"v=DKIM1; h=sha256; k=rsa; p=MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAiweykoi+o48IOGuP7GR3X0MOExCUDY/BCRHoWBnh3rChl7WhdyCxW3jgq1daEjPPqoi7sJvdg5hEQVsgVRQP4DcnQDVjGMbASQtrY4WmB1VebF+RPJB2ECPsEDTpeiI5ZyUAwJaVX7r6bznU67g7LvFq35yIo4sdlmtZGV+i0H4cpYH9+3JJ78k\" \"m4KXwaf9xUJCWF6nxeD+qG6Fyruw1Qlbds2r85U9dkNDVAS3gioCvELryh1TxKGiVTkg4wqHTyHfWsp7KD3WQHYJn0RyfJJu6YEmL77zonn7p2SRMvTMP3ZEXibnC9gz3nnhR6wcYL8Q7zXypKTMD58bTixDSJwIDAQAB\""
  ttl     = 1
  proxied = false
}
