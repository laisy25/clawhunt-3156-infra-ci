output "vpc_id" {
  description = "dev 环境 VPC"
  value       = alicloud_vpc.main.id
}

output "app_security_group_id" {
  description = "dev 环境应用层安全组"
  value       = alicloud_security_group.app.id
}

output "assets_bucket" {
  description = "dev 环境对象存储桶（私有读写）"
  value       = alicloud_oss_bucket.assets.bucket
}

output "database_endpoint" {
  description = "dev 环境数据库连接地址（内网）"
  value       = alicloud_db_instance.main.connection_string
}

output "database_instance_id" {
  description = "dev 环境数据库实例 ID（供后续工单注入连接串使用）"
  value       = alicloud_db_instance.main.id
}

output "vswitch_ids" {
  description = "dev 环境交换机 ID 列表（应用层与数据层）"
  value       = [alicloud_vswitch.app.id, alicloud_vswitch.data.id]
}
