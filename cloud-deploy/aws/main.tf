# App Runner deployment of go-relay from ECR, with a scoped instance role, Secrets Manager for
# the HMAC key (value added out of band, never in state), a 5xx alarm and keyless CI deploys.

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

# App Runner pulls from ECR with this role.
resource "aws_iam_role" "access" {
  name = "${var.service_name}-apprunner-ecr"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "build.apprunner.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "access_ecr" {
  role       = aws_iam_role.access.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

# The running container may read exactly one secret.
resource "aws_iam_role" "instance" {
  name = "${var.service_name}-apprunner-instance"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "tasks.apprunner.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

locals {
  instance_policy = {
    Version = "2012-10-17"
    Statement = [{
      Sid      = "ReadRelayHmac"
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = [aws_secretsmanager_secret.hmac.arn]
    }]
  }
}

resource "aws_iam_role_policy" "instance_reads_hmac" {
  name   = "read-hmac"
  role   = aws_iam_role.instance.id
  policy = jsonencode(local.instance_policy)
}

resource "aws_apprunner_auto_scaling_configuration_version" "relay" {
  auto_scaling_configuration_name = var.service_name
  min_size                        = 1
  max_size                        = var.max_instances
  max_concurrency                 = 80
}

resource "aws_apprunner_service" "relay" {
  service_name                   = var.service_name
  auto_scaling_configuration_arn = aws_apprunner_auto_scaling_configuration_version.relay.arn

  source_configuration {
    auto_deployments_enabled = false
    authentication_configuration {
      access_role_arn = aws_iam_role.access.arn
    }
    image_repository {
      image_repository_type = "ECR"
      image_identifier      = "${aws_ecr_repository.relay.repository_url}:${var.image_tag}"
      image_configuration {
        port = "8080"
        runtime_environment_variables = {
          OUT_SHEET   = "/tmp/runs.jsonl"
          KILL_FILE   = "/tmp/KILL"
          FORWARD_URL = var.forward_url
        }
        runtime_environment_secrets = {
          RELAY_HMAC_SECRET = aws_secretsmanager_secret.hmac.arn
        }
      }
    }
  }

  instance_configuration {
    cpu               = "256"
    memory            = "512"
    instance_role_arn = aws_iam_role.instance.arn
  }

  health_check_configuration {
    protocol            = "HTTP"
    path                = "/health"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 1
    unhealthy_threshold = 3
  }

  depends_on = [aws_iam_role_policy_attachment.access_ecr, aws_iam_role_policy.instance_reads_hmac]
}

resource "aws_cloudwatch_metric_alarm" "relay_5xx" {
  alarm_name          = "${var.service_name}-5xx"
  alarm_description   = "go-relay returned 5xx responses (502 = downstream forward failed after retries; 503 = KILL switch)."
  namespace           = "AWS/AppRunner"
  metric_name         = "5xxStatusResponses"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions = {
    ServiceName = aws_apprunner_service.relay.service_name
    ServiceID   = aws_apprunner_service.relay.service_id
  }
  alarm_actions = var.alarm_sns_topic_arn == "" ? [] : [var.alarm_sns_topic_arn]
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
        Action   = ["apprunner:UpdateService", "apprunner:StartDeployment", "apprunner:DescribeService"]
        Resource = [aws_apprunner_service.relay.arn]
      },
      {
        Sid       = "PassOnlyAccessRole"
        Effect    = "Allow"
        Action    = ["iam:PassRole"]
        Resource  = [aws_iam_role.access.arn, aws_iam_role.instance.arn]
        Condition = { StringEquals = { "iam:PassedToService" = "apprunner.amazonaws.com" } }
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
