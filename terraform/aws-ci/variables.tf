variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "github_sub_prefix" {
  description = <<-EOT
    The `sub` claim prefix GitHub puts in this repo's OIDC tokens.

    This repo has immutable subject claims enabled, so the prefix embeds the
    numeric owner and repo IDs rather than their names - which means a rename
    can't silently hand the role to a different repo, but also that the plain
    "repo:owner/name" form used by older repos (sounds-of-craig) does NOT match
    and fails with "Not authorized to perform sts:AssumeRoleWithWebIdentity".

    Read the current value with:
      gh api repos/matthenry87/homelab/actions/oidc/customization/sub
  EOT
  type        = string
  default     = "repo:matthenry87@3778394/homelab@1481445375"
}

variable "state_bucket" {
  description = "Bucket holding the Terraform state these roles may touch."
  type        = string
  default     = "matthenry87-homelab-tfstate"
}

variable "state_key_prefix" {
  description = "Key prefix within the bucket that CI is allowed to read/write."
  type        = string
  default     = "cloudflare"
}
