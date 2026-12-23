terraform {
  required_version = ">= 1.7"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.23"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      app        = "go-relay"
      managed-by = "terraform"
    }
  }
}
