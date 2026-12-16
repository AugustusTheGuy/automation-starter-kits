variable "project_id" {
  description = "Google Cloud project that hosts the relay."
  type        = string
}

variable "region" {
  description = "Cloud Run and Artifact Registry region."
  type        = string
  default     = "us-west1"
}

variable "service_name" {
  type    = string
  default = "go-relay"
}

variable "image" {
  description = "Container image to run. Pin a digest (…@sha256:…) or an immutable version tag; ':latest' is rejected."
  type        = string
  validation {
    condition     = !endswith(var.image, ":latest") && length(regexall(":|@sha256:", var.image)) > 0
    error_message = "Pin the image to a version tag or a digest; ':latest' and untagged images are not allowed."
  }
}

variable "forward_url" {
  description = "Optional downstream URL the relay forwards accepted events to."
  type        = string
  default     = ""
}

variable "max_instances" {
  type    = number
  default = 3
  validation {
    condition     = var.max_instances >= 1 && var.max_instances <= 20
    error_message = "max_instances must be between 1 and 20."
  }
}

variable "public" {
  description = "Allow unauthenticated invocations. Webhook senders can't send Google ID tokens, so the relay's HMAC check is the gate when this is true."
  type        = bool
  default     = true
}

variable "github_repository" {
  description = "owner/repo allowed to deploy through Workload Identity Federation (no JSON keys)."
  type        = string
  default     = "AugustusTheGuy/automation-starter-kits"
}

variable "enable_apis" {
  type    = bool
  default = true
}
