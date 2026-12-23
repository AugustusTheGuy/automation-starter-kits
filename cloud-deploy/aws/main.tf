# ECS Express Mode deployment of go-relay from ECR: Fargate behind an AWS-managed load balancer,
# Secrets Manager for the HMAC key (value added out of band, never in state) and keyless CI deploys.
# Express Mode replaced App Runner here: AWS closed App Runner to new customers on 2026-04-30.

data "aws_caller_identity" "current" {}

resource "aws_ecr_repository" "relay" {
  name                 = var.service_name
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_ecr_lifecycle_policy" "relay" {
  repository = aws_ecr_repository.relay.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 10 most recent images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_secretsmanager_secret" "hmac" {
  name                    = "${var.service_name}/hmac"
  description             = "HMAC key for X-Relay-Signature. Value is set with the CLI, not Terraform."
  recovery_window_in_days = 7
}

# ECS uses this role to pull the image, write logs and inject the one secret. The container itself
# gets no task role, because go-relay calls no AWS API.
resource "aws_iam_role" "execution" {
  name = "${var.service_name}-ecs-execution"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_reads_hmac" {
  name = "read-hmac"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "ReadRelayHmac"
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = [aws_secretsmanager_secret.hmac.arn]
    }]
  })
}

# ECS manages the load balancer, certificate, security groups and scaling with this role.
resource "aws_iam_role" "infrastructure" {
  name = "${var.service_name}-ecs-infrastructure"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ecs.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "infrastructure" {
  role       = aws_iam_role.infrastructure.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices"
}

resource "aws_cloudwatch_log_group" "relay" {
  name              = "/ecs/${var.service_name}"
  retention_in_days = 30
}

resource "aws_ecs_express_gateway_service" "relay" {
  service_name            = var.service_name
  execution_role_arn      = aws_iam_role.execution.arn
  infrastructure_role_arn = aws_iam_role.infrastructure.arn
  health_check_path       = "/health"
  cpu                     = "256"
  memory                  = "512"

  primary_container {
    image          = "${aws_ecr_repository.relay.repository_url}:${var.image_tag}"
    container_port = 8080

    aws_logs_configuration {
      log_group         = aws_cloudwatch_log_group.relay.name
      log_stream_prefix = "relay"
    }

    environment {
      name  = "OUT_SHEET"
      value = "/tmp/runs.jsonl"
    }
    environment {
      name  = "KILL_FILE"
      value = "/tmp/KILL"
    }
    environment {
      name  = "FORWARD_URL"
      value = var.forward_url
    }

    secret {
      name       = "RELAY_HMAC_SECRET"
      value_from = aws_secretsmanager_secret.hmac.arn
    }
  }

  scaling_target {
    min_task_count            = 1
    max_task_count            = var.max_instances
    auto_scaling_metric       = "AVERAGE_CPU"
    auto_scaling_target_value = 60
  }

  depends_on = [
    aws_iam_role_policy_attachment.execution,
    aws_iam_role_policy.execution_reads_hmac,
    aws_iam_role_policy_attachment.infrastructure,
  ]
}

# Express Mode creates the load balancer, so its name is known only after the first apply. Set
# alb_arn_suffix then to add this alarm. The load balancer can be shared by other Express services.
resource "aws_cloudwatch_metric_alarm" "relay_5xx" {
  count               = var.alb_arn_suffix == "" ? 0 : 1
  alarm_name          = "${var.service_name}-5xx"
  alarm_description   = "Targets returned 5xx (502 = downstream forward failed after retries; 503 = KILL switch)."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { LoadBalancer = var.alb_arn_suffix }
  alarm_actions       = var.alarm_sns_topic_arn == "" ? [] : [var.alarm_sns_topic_arn]
}

# ---- Keyless deploys from GitHub Actions (OIDC) ----
resource "aws_iam_openid_connect_provider" "github" {
  count           = var.create_github_oidc_provider ? 1 : 0
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
}

locals {
  oidc_provider_arn = var.create_github_oidc_provider ? aws_iam_openid_connect_provider.github[0].arn : "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"

  deploy_trust = {
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = local.oidc_provider_arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${var.github_repository}:ref:refs/heads/main"
        }
      }
    }]
  }

  deploy_policy = {
    Version = "2012-10-17"
    Statement = [
      { Sid = "EcrLogin", Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = ["*"] },
      {
        Sid      = "PushRelayImages"
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage"]
        Resource = [aws_ecr_repository.relay.arn]
      },
      {
        Sid      = "RollRelayService"
        Effect   = "Allow"
        Action   = ["ecs:DescribeExpressGatewayService", "ecs:UpdateExpressGatewayService"]
        Resource = [aws_ecs_express_gateway_service.relay.service_arn]
      },
      # AWS lists these as dependent actions of UpdateExpressGatewayService.
      {
        Sid      = "ExpressDependentActions"
        Effect   = "Allow"
        Action   = ["ecs:RegisterTaskDefinition", "ecs:CreateGateway", "ecs:AssociateGatewayWithCluster"]
        Resource = ["*"]
      },
      {
        Sid       = "PassOnlyRelayRoles"
        Effect    = "Allow"
        Action    = ["iam:PassRole"]
        Resource  = [aws_iam_role.execution.arn, aws_iam_role.infrastructure.arn]
        Condition = { StringEquals = { "iam:PassedToService" = ["ecs-tasks.amazonaws.com", "ecs.amazonaws.com"] } }
      }
    ]
  }
}

resource "aws_iam_role" "deploy" {
  name               = "${var.service_name}-github-deploy"
  assume_role_policy = jsonencode(local.deploy_trust)
}

resource "aws_iam_role_policy" "deploy" {
  name   = "deploy-go-relay"
  role   = aws_iam_role.deploy.id
  policy = jsonencode(local.deploy_policy)
}
