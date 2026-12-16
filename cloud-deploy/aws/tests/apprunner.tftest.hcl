# Runs with mocked providers: no AWS account or credentials needed.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
    }
  }
}

override_resource {
  target = aws_ecr_repository.relay
  values = {
    arn            = "arn:aws:ecr:us-west-2:123456789012:repository/go-relay"
    repository_url = "123456789012.dkr.ecr.us-west-2.amazonaws.com/go-relay"
  }
}

override_resource {
  target = aws_secretsmanager_secret.hmac
  values = {
    arn = "arn:aws:secretsmanager:us-west-2:123456789012:secret:go-relay/hmac-AbCdEf"
  }
}

override_resource {
  target = aws_iam_role.access
  values = { arn = "arn:aws:iam::123456789012:role/go-relay-apprunner-ecr" }
}

override_resource {
  target = aws_iam_role.instance
  values = { arn = "arn:aws:iam::123456789012:role/go-relay-apprunner-instance" }
}

override_resource {
  target = aws_iam_openid_connect_provider.github
  values = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
}

override_resource {
  target = aws_apprunner_service.relay
  values = {
    arn         = "arn:aws:apprunner:us-west-2:123456789012:service/go-relay/abc123"
    service_id  = "abc123"
    service_url = "abc123.us-west-2.awsapprunner.com"
  }
}

override_resource {
  target = aws_apprunner_auto_scaling_configuration_version.relay
  values = { arn = "arn:aws:apprunner:us-west-2:123456789012:autoscalingconfiguration/go-relay/1/abc" }
}

override_resource {
  target = aws_iam_role.deploy
  values = { arn = "arn:aws:iam::123456789012:role/go-relay-github-deploy" }
}

variables {
  image_tag = "0.1.0"
}

run "service_shape" {
  command = apply

  assert {
    condition     = aws_apprunner_service.relay.health_check_configuration[0].path == "/health"
    error_message = "Health check must hit /health."
  }
  assert {
    condition     = aws_apprunner_service.relay.source_configuration[0].image_repository[0].image_identifier == "123456789012.dkr.ecr.us-west-2.amazonaws.com/go-relay:0.1.0"
    error_message = "Image must come from this ECR repo at the pinned tag."
  }
  assert {
    condition     = aws_apprunner_service.relay.source_configuration[0].auto_deployments_enabled == false
    error_message = "Deploys happen from CI on purpose, not on every push to ECR."
  }
  assert {
    condition     = output.service_url == "https://abc123.us-west-2.awsapprunner.com"
    error_message = "service_url output should be an https URL."
  }
}

run "secrets_and_registry_hygiene" {
  command = apply

  assert {
    condition     = !contains(keys(aws_apprunner_service.relay.source_configuration[0].image_repository[0].image_configuration[0].runtime_environment_variables), "RELAY_HMAC_SECRET")
    error_message = "The HMAC key must never be a plain environment variable."
  }
  assert {
    condition     = aws_apprunner_service.relay.source_configuration[0].image_repository[0].image_configuration[0].runtime_environment_secrets["RELAY_HMAC_SECRET"] == aws_secretsmanager_secret.hmac.arn
    error_message = "The HMAC key must come from Secrets Manager."
  }
  assert {
    condition     = aws_ecr_repository.relay.image_tag_mutability == "IMMUTABLE" && aws_ecr_repository.relay.image_scanning_configuration[0].scan_on_push
    error_message = "ECR tags must be immutable and scanned on push."
  }
}

run "instance_role_reads_one_secret" {
  command = apply

  assert {
    condition     = jsondecode(aws_iam_role_policy.instance_reads_hmac.policy).Statement[0].Action == ["secretsmanager:GetSecretValue"]
    error_message = "Instance role may only call GetSecretValue."
  }
  assert {
    condition     = jsondecode(aws_iam_role_policy.instance_reads_hmac.policy).Statement[0].Resource == [aws_secretsmanager_secret.hmac.arn]
    error_message = "Instance role may only read the relay secret."
  }
}

run "deploy_role_is_scoped" {
  command = apply

  assert {
    condition     = jsondecode(aws_iam_role.deploy.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:AugustusTheGuy/automation-starter-kits:ref:refs/heads/main"
    error_message = "Only this repository's main branch may assume the deploy role."
  }
  assert {
    condition = alltrue([
      for s in jsondecode(aws_iam_role_policy.deploy.policy).Statement :
      !contains(s.Action, "*") && (s.Sid == "EcrLogin" || !contains(s.Resource, "*"))
    ])
    error_message = "No wildcard actions, and wildcard resources only for ecr:GetAuthorizationToken."
  }
}

run "existing_oidc_provider" {
  command = apply
  variables {
    create_github_oidc_provider = false
  }
  assert {
    condition     = length(aws_iam_openid_connect_provider.github) == 0
    error_message = "Reuse the account's existing GitHub OIDC provider when asked."
  }
  assert {
    condition     = jsondecode(aws_iam_role.deploy.assume_role_policy).Statement[0].Principal.Federated == "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
    error_message = "Trust policy should point at the existing provider."
  }
}

run "rejects_latest_tag" {
  command = plan
  variables {
    image_tag = "latest"
  }
  expect_failures = [var.image_tag]
}
