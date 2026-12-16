output "service_url" {
  value = "https://${aws_apprunner_service.relay.service_url}"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.relay.repository_url
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}

output "service_arn" {
  value = aws_apprunner_service.relay.arn
}
