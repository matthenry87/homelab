# GitHub Actions assumes a scoped role via OIDC - no long-lived AWS keys in the
# repo. The only static secret CI holds is CLOUDFLARE_API_TOKEN, because
# Cloudflare has no OIDC federation to assume into.
#
# The account-level OIDC provider already exists (created by the sounds-of-craig
# infra); AWS allows exactly one per URL, so this reads it rather than owning it.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

locals {
  state_bucket_arn = "arn:aws:s3:::${var.state_bucket}"
  state_objects    = "arn:aws:s3:::${var.state_bucket}/${var.state_key_prefix}/*"
}

# Terraform's S3 backend needs to see the bucket and read the state object. Both
# roles get this; only the apply role gets the write statement below.
data "aws_iam_policy_document" "state_read" {
  statement {
    sid       = "ListStateBucket"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation", "s3:GetBucketVersioning"]
    resources = [local.state_bucket_arn]
  }

  statement {
    sid       = "ReadState"
    actions   = ["s3:GetObject"]
    resources = [local.state_objects]
  }
}

# --- plan: read-only, trusted only for pull_request-triggered runs ---

data "aws_iam_policy_document" "assume_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    effect  = "Allow"

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # GitHub issues this exact sub (no ref/branch) for pull_request-triggered runs.
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["${var.github_sub_prefix}:pull_request"]
    }
  }
}

resource "aws_iam_role" "terraform_plan" {
  name               = "homelab-terraform-plan"
  description        = "Read homelab Terraform state for plan-on-PR."
  assume_role_policy = data.aws_iam_policy_document.assume_plan.json
}

resource "aws_iam_role_policy" "terraform_plan" {
  name   = "tfstate-read-only"
  role   = aws_iam_role.terraform_plan.id
  policy = data.aws_iam_policy_document.state_read.json
}

# --- apply: state read-write, trusted only for pushes to main ---

data "aws_iam_policy_document" "assume_apply" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    effect  = "Allow"

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["${var.github_sub_prefix}:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "terraform_apply" {
  name               = "homelab-terraform-apply"
  description        = "Read/write homelab Terraform state for apply-on-merge."
  assume_role_policy = data.aws_iam_policy_document.assume_apply.json
}

# Writes cover the state object and its sibling `.tflock` object (S3-native
# locking), and nothing else in the account. The blast radius of these creds is
# one key prefix in one bucket - the real power is the Cloudflare token.
data "aws_iam_policy_document" "state_write" {
  source_policy_documents = [data.aws_iam_policy_document.state_read.json]

  statement {
    sid       = "WriteState"
    actions   = ["s3:PutObject", "s3:DeleteObject"]
    resources = [local.state_objects]
  }
}

resource "aws_iam_role_policy" "terraform_apply" {
  name   = "tfstate-read-write"
  role   = aws_iam_role.terraform_apply.id
  policy = data.aws_iam_policy_document.state_write.json
}
