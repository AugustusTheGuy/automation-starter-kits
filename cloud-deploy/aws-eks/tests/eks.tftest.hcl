# terraform test: no AWS account, every resource is simulated.
mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["us-west-2a", "us-west-2b", "us-west-2c"] }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333" }
  }
  mock_data "aws_partition" {
    defaults = { partition = "aws" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/mock" }
  }
  mock_resource "aws_eks_cluster" {
    defaults = { vpc_config = { cluster_security_group_id = "sg-cluster" } }
  }
  mock_resource "aws_db_instance" {
    defaults = { master_user_secret = [{ secret_arn = "arn:aws:secretsmanager:us-west-2:111122223333:secret:rds!db-1", kms_key_id = "k", secret_status = "active" }] }
  }
  mock_resource "aws_secretsmanager_secret" {
    defaults = { arn = "arn:aws:secretsmanager:us-west-2:111122223333:secret:relay-eks/hmac" }
  }
  mock_resource "aws_sns_topic" {
    defaults = { arn = "arn:aws:sns:us-west-2:111122223333:alarms" }
  }
  mock_resource "aws_launch_template" {
    defaults = { id = "lt-0123456789abcdef0", latest_version = 1 }
  }
}

variables {
  allowed_cidrs = ["203.0.113.7/32"]
}

run "nothing_private_is_reachable_from_the_internet" {
  assert {
    condition     = !aws_db_instance.this.publicly_accessible && aws_vpc_security_group_ingress_rule.database.cidr_ipv4 == null && aws_vpc_security_group_ingress_rule.database.referenced_security_group_id == "sg-cluster"
    error_message = "The database must accept connections from the cluster only."
  }
  assert {
    condition     = alltrue([for s in values(aws_subnet.private) : s.map_public_ip_on_launch != true]) && alltrue([for s in values(aws_subnet.public) : s.map_public_ip_on_launch != true])
    error_message = "No subnet may hand out public addresses by default."
  }
  assert {
    condition     = tolist(aws_eks_cluster.this.vpc_config[0].public_access_cidrs) == tolist(["203.0.113.7/32"]) && aws_eks_cluster.this.vpc_config[0].endpoint_private_access
    error_message = "The Kubernetes API must be limited to allowed_cidrs."
  }
}

run "spread_over_two_zones" {
  assert {
    condition     = length(aws_subnet.private) == 2 && length(aws_subnet.database) == 2 && length(distinct([for s in concat(values(aws_subnet.public), values(aws_subnet.private), values(aws_subnet.database)) : s.cidr_block])) == 6
    error_message = "Want two zones and six different address ranges."
  }
  assert {
    condition     = aws_eks_node_group.this.scaling_config[0].min_size >= 2
    error_message = "One node would make every node failure an outage."
  }
}

run "no_password_in_state" {
  assert {
    condition     = aws_db_instance.this.manage_master_user_password && aws_db_instance.this.password == null
    error_message = "RDS must create the password in Secrets Manager."
  }
}

run "the_relay_can_read_two_secrets_and_nothing_else" {
  assert {
    condition = length(jsondecode(aws_iam_role_policy.relay.policy).Statement) == 1 && toset(jsondecode(aws_iam_role_policy.relay.policy).Statement[0].Resource) == toset([
      "arn:aws:secretsmanager:us-west-2:111122223333:secret:rds!db-1",
      "arn:aws:secretsmanager:us-west-2:111122223333:secret:relay-eks/hmac",
    ])
    error_message = "The relay role must name exactly its two secrets."
  }
  assert {
    condition     = alltrue([for a in jsondecode(aws_iam_role_policy.relay.policy).Statement[0].Action : !strcontains(a, "*")])
    error_message = "No wildcard actions."
  }
}

run "nodes_are_hardened" {
  assert {
    condition     = aws_launch_template.node.metadata_options[0].http_tokens == "required" && aws_launch_template.node.metadata_options[0].http_put_response_hop_limit == 1
    error_message = "Pods must not be able to reach the node's credentials."
  }
  assert {
    condition     = tobool(aws_launch_template.node.block_device_mappings[0].ebs[0].encrypted) && aws_db_instance.this.storage_encrypted
    error_message = "Disks must be encrypted."
  }
}

run "network_policies_are_enforced" {
  assert {
    condition     = jsondecode(aws_eks_addon.before_nodes["vpc-cni"].configuration_values).enableNetworkPolicy == "true"
    error_message = "Without this setting EKS accepts NetworkPolicy objects and ignores them."
  }
}

run "the_lab_can_be_removed_completely" {
  assert {
    condition     = aws_db_instance.this.skip_final_snapshot && !aws_db_instance.this.deletion_protection && aws_secretsmanager_secret.hmac.recovery_window_in_days == 0 && alltrue([for r in values(aws_ecr_repository.this) : r.force_delete])
    error_message = "Something would survive terraform destroy and keep costing money."
  }
  assert {
    condition     = length(aws_nat_gateway.this) == 1 && !aws_db_instance.this.multi_az && aws_eks_cluster.this.upgrade_policy[0].support_type == "STANDARD"
    error_message = "The lab should use the cheap settings."
  }
}

run "production_mode_is_safe_and_redundant" {
  variables {
    production = true
  }
  assert {
    condition     = aws_db_instance.this.multi_az && aws_db_instance.this.deletion_protection && !aws_db_instance.this.skip_final_snapshot && aws_db_instance.this.backup_retention_period >= 14 && aws_eks_cluster.this.deletion_protection
    error_message = "Production needs a standby, backups and protection from deletion."
  }
  assert {
    condition     = length(aws_nat_gateway.this) == 2 && length(distinct([for t in values(aws_route_table.private) : one(t.route).nat_gateway_id])) == 2
    error_message = "Each zone needs its own NAT gateway, or losing one zone cuts off both."
  }
}

run "budget_alerts_need_an_address" {
  variables {
    alert_email = "ops@example.com"
  }
  assert {
    condition     = length(aws_budgets_budget.this) == 1 && aws_budgets_budget.this[0].limit_amount == "20" && length(aws_sns_topic_subscription.email) == 1
    error_message = "Want one budget of 20 USD."
  }
}

run "refuses_the_whole_internet" {
  command = plan
  variables {
    allowed_cidrs = ["0.0.0.0/0"]
  }
  expect_failures = [var.allowed_cidrs]
}

run "refuses_a_single_node" {
  command = plan
  variables {
    node_count = { min = 1, desired = 1, max = 1 }
  }
  expect_failures = [var.node_count]
}
