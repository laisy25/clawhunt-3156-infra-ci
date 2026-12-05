# 负例 fixture：数据库白名单 0.0.0.0/0，checkov 必须失败
resource "alicloud_db_instance" "bad" {
  engine           = "PostgreSQL"
  engine_version   = "16.0"
  instance_type    = "pg.n2.2c.2m"
  instance_storage = 20
  security_ips     = ["0.0.0.0/0"]
}
