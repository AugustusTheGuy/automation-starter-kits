variable "region" {
  type    = string
  default = "us-west-2"
}

variable "name" {
  description = "Name and Project tag of everything in this stack."
  type        = string
  default     = "relay-eks"
}

variable "kubernetes_version" {
  type    = string
  default = "1.37"
}

variable "allowed_cidrs" {
  description = "Networks that may reach the Kubernetes API and the load balancer, such as [\"203.0.113.7/32\"]."
  type        = list(string)
  validation {
    condition     = length(var.allowed_cidrs) > 0 && !contains(var.allowed_cidrs, "0.0.0.0/0")
    error_message = "Name your own network. This lab must not be open to the whole internet."
  }
}

variable "node_instance_types" {
  description = "c7i-flex.large is on the list of types that new free-plan accounts may start."
  type        = list(string)
  default     = ["c7i-flex.large"]
}

variable "node_count" {
  type    = object({ min = number, desired = number, max = number })
  default = { min = 2, desired = 2, max = 3 }
  validation {
    condition     = var.node_count.min >= 2
    error_message = "Two nodes is the minimum: with one, losing a node is an outage."
  }
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "production" {
  description = "Settings that cost more or get in the way of a teardown: a standby database, one NAT gateway per zone, deletion protection and a final snapshot."
  type        = bool
  default     = false
}

variable "alert_email" {
  description = "Where budget and CloudWatch alarms go. Empty means no notifications."
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  type    = number
  default = 20
}
