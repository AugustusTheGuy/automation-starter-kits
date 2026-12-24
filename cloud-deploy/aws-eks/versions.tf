terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.23" }
  }
}

provider "aws" {
  region = var.region
  default_tags { tags = local.tags }
}

locals {
  # down.sh searches for this tag after a destroy, to prove nothing billable is left.
  tags = { Project = var.name, ManagedBy = "terraform" }
}
