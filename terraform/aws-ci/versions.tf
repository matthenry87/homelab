terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }

  # Same bucket as the Cloudflare config, different key. Credentials come from
  # the environment (AWS_PROFILE=sounds-of-craig) - this module is applied from
  # a laptop, never by CI, so CI never needs IAM permissions of its own.
  backend "s3" {
    bucket       = "matthenry87-homelab-tfstate"
    key          = "aws-ci/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
}
