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
  target = aws_iam_role.execution
  values = { arn = "arn:aws:iam::123456789012:role/go-relay-ecs-execution" }
}

override_resource {
  target = aws_iam_role.infrastructure
  values = { arn = "arn:aws:iam::123456789012:role/go-relay-ecs-infrastructure" }
}

override_resource {
  target = aws_iam_openid_connect_provider.github
  values = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
}

override_resource {
  target = aws_ecs_express_gateway_service.relay
  values = {
    service_arn   = "arn:aws:ecs:us-west-2:123456789012:service/default/go-relay"
    ingress_paths = [{ access_type = "PUBLIC", endpoint = "go-relay.ecs.us-west-2.on.aws" }]
  }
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
    condition     = aws_ecs_express_gateway_service.relay.health_check_path == "/health"
    error_message = "Health check must hit /health."
  }
  assert {
    condition     = aws_ecs_express_gateway_service.relay.primary_container[0].image == "123456789012.dkr.ecr.us-west-2.amazonaws.com/go-relay:0.1.0"
    error_message = "Image must come from this ECR repo at the pinned tag."
  }
  assert {
    condition     = aws_ecs_express_gateway_service.relay.primary_container[0].container_port == 8080
    error_message = "go-relay listens on 8080; the Express Mode default is 80."
  }
  assert {
    condition     = aws_ecs_express_gateway_service.relay.scaling_target[0].max_task_count == 3
    error_message = "Scaling must be capped; the Express Mode default is 20 tasks."
  }
  assert {
    condition     = output.service_url == "https://go-relay.ecs.us-west-2.on.aws"
    error_message = "service_url output should be an https URL."
  }
}

run "secrets_and_registry_hygiene" {
  command = apply

  assert {
    condition     = !contains([for e in aws_ecs_express_gateway_service.relay.primary_container[0].environment : e.name], "RELAY_HMAC_SECRET")
    error_message = "The HMAC key must never be a plain environment variable."
  }
  assert {
    condition     = one([for x in aws_ecs_express_gateway_service.relay.primary_container[0].secret : x.value_from if x.name == "RELAY_HMAC_SECRET"]) == aws_secretsmanager_secret.hmac.arn
    error_message = "The HMAC key must come from Secrets Manager."
  }
  assert {
    condition     = aws_ecr_repository.relay.image_tag_mutability == "IMMUTABLE" && aws_ecr_repository.relay.image_scanning_configuration[0].scan_on_push
    error_message = "ECR tags must be immutable and scanned on push."
  }
}

run "roles_are_least_privilege" {
  command = apply

  assert {
    condition     = jsondecode(aws_iam_role_policy.execution_reads_hmac.policy).Statement[0].Action == ["secretsmanager:GetSecretValue"]
    error_message = "The execution role's inline policy may only call GetSecretValue."
  }
  assert {
    condition     = jsondecode(aws_iam_role_policy.execution_reads_hmac.policy).Statement[0].Resource == [aws_secretsmanager_secret.hmac.arn]
    error_message = "The execution role may only read the relay secret."
  }
  assert {
    condition     = aws_ecs_express_gateway_service.relay.task_role_arn == null || aws_ecs_express_gateway_service.relay.task_role_arn == ""
    error_message = "go-relay calls no AWS API, so its container must not get a task role."
  }
}

run "alarm_waits_for_the_load_balancer" {
  command = apply
  assert {
    condition     = length(aws_cloudwatch_metric_alarm.relay_5xx) == 0
    error_message = "No alarm until the load balancer is known."
  }
}

run "alarm_watches_the_load_balancer" {
  command = apply
  variables {
    alb_arn_suffix = "app/ecs-express/0123456789abcdef"
  }
  assert {
    condition     = aws_cloudwatch_metric_alarm.relay_5xx[0].dimensions["LoadBalancer"] == "app/ecs-express/0123456789abcdef"
    error_message = "The alarm must watch the given load balancer."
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
      !anytrue([for a in s.Action : endswith(a, "*")]) && (contains(["EcrLogin", "ExpressDependentActions"], s.Sid) || !contains(s.Resource, "*"))
    ])
    error_message = "No wildcard actions, and wildcard resources only for the ECR login and the Express Mode dependent actions."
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
