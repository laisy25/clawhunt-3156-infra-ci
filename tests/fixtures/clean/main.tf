# 正例 fixture：三条策略都应放行
resource "alicloud_security_group" "ok" {
  security_group_name = "fixture-ok-sg"
  vpc_id              = "vpc-fixture"
  description         = "positive fixture"
}

resource "alicloud_security_group_rule" "scoped" {
  type              = "ingress"
  ip_protocol       = "tcp"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "443/443"
  priority          = 1
  security_group_id = alicloud_security_group.ok.id
  cidr_ip           = "10.20.0.0/16"
}

resource "alicloud_oss_bucket_acl" "private_acl" {
  bucket = "fixture-private-bucket"
  acl    = "private"
}

resource "alicloud_db_instance" "ok" {
  engine           = "PostgreSQL"
  engine_version   = "16.0"
  instance_type    = "pg.n2.2c.2m"
  instance_storage = 20
  security_ips     = ["10.20.0.0/16"]
}
