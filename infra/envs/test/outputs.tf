output "vpc_id" {
  description = "test 环境 VPC"
  value       = alicloud_vpc.main.id
}

output "app_security_group_id" {
  description = "test 环境应用层安全组"
  value       = alicloud_security_group.app.id
}

output "assets_bucket" {
  description = "test 环境对象存储桶（私有读写）"
  value       = alicloud_oss_bucket.assets.bucket
}

output "database_endpoint" {
  description = "test 环境数据库连接地址（内网）"
  value       = alicloud_db_instance.main.connection_string
}
