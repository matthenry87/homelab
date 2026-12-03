variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "github_repo" {
  description = "owner/name of the GitHub repo allowed to assume these roles."
  type        = string
  default     = "matthenry87/homelab"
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
