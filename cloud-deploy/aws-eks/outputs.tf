output "region" { value = var.region }
output "cluster_name" { value = aws_eks_cluster.this.name }
output "vpc_id" { value = aws_vpc.this.id }
output "database_host" { value = aws_db_instance.this.address }
output "database_id" { value = aws_db_instance.this.identifier }
output "database_secret_arn" { value = aws_db_instance.this.master_user_secret[0].secret_arn }
output "hmac_secret_arn" { value = aws_secretsmanager_secret.hmac.arn }
output "repositories" { value = { for k, r in aws_ecr_repository.this : k => r.repository_url } }
output "allowed_cidrs" { value = join(",", var.allowed_cidrs) }
output "public_cidrs" { value = [for s in aws_subnet.public : s.cidr_block] }
output "database_cidrs" { value = [for s in aws_subnet.database : s.cidr_block] }
