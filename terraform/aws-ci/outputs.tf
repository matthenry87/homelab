output "plan_role_arn" {
  description = "Set as the repo variable AWS_TERRAFORM_PLAN_ROLE_ARN."
  value       = aws_iam_role.terraform_plan.arn
}

output "apply_role_arn" {
  description = "Set as the repo variable AWS_TERRAFORM_APPLY_ROLE_ARN."
  value       = aws_iam_role.terraform_apply.arn
}
