variable "region" {
  type    = string
  default = "us-west-2"
}

variable "service_name" {
  type    = string
  default = "go-relay"
}

variable "image_tag" {
  description = "Immutable tag pushed to the ECR repository (for example the git SHA). ':latest' is rejected."
  type        = string
  validation {
    condition     = var.image_tag != "latest" && length(var.image_tag) > 0
    error_message = "Use an immutable tag such as a version or git SHA, not 'latest'."
  }
}

variable "forward_url" {
  type    = string
  default = ""
}

variable "max_instances" {
  type    = number
  default = 3
  validation {
    condition     = var.max_instances >= 1 && var.max_instances <= 25
    error_message = "max_instances must be between 1 and 25."
  }
}

variable "github_repository" {
  description = "owner/repo allowed to assume the deploy role through GitHub OIDC (no access keys)."
  type        = string
  default     = "AugustusTheGuy/automation-starter-kits"
}

variable "create_github_oidc_provider" {
  description = "Set false if the account already has the token.actions.githubusercontent.com provider."
  type        = bool
  default     = true
}

variable "alarm_sns_topic_arn" {
  description = "Optional SNS topic for the 5xx alarm."
  type        = string
  default     = ""
}

variable "alb_arn_suffix" {
  description = "Load balancer ARN suffix (app/<name>/<id>) that Express Mode created. Empty until the first apply; set it to add the 5xx alarm."
  type        = string
  default     = ""
}
