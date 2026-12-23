output "service_url" {
  value = "https://${trimsuffix(trimprefix(one([for p in aws_ecs_express_gateway_service.relay.ingress_paths : p.endpoint if p.access_type == "PUBLIC"]), "https://"), "/")}"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.relay.repository_url
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}

output "service_arn" {
  value = aws_ecs_express_gateway_service.relay.service_arn
}
