terraform {
  required_version = ">= 1.10"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.29"
    }
  }

  # State lives in S3 (versioned + encrypted) so it survives the laptop and can
  # be run from anywhere. `use_lockfile` is S3-native locking - no DynamoDB table.
  backend "s3" {
    bucket       = "matthenry87-homelab-tfstate"
    key          = "cloudflare/terraform.tfstate"
    region       = "us-east-1"
    profile      = "sounds-of-craig"
    encrypt      = true
    use_lockfile = true
  }
}

# Credentials come from the environment, never from a file in this repo:
#   export CLOUDFLARE_API_TOKEN=...
provider "cloudflare" {}
