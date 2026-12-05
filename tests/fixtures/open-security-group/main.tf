# 负例 fixture：0.0.0.0/0 入站，checkov 必须失败（AC2）
resource "alicloud_security_group" "bad" {
  security_group_name = "fixture-open-sg"
  vpc_id              = "vpc-fixture"
  description         = "negative fixture"
}

resource "alicloud_security_group_rule" "open_ssh" {
  type              = "ingress"
  ip_protocol       = "tcp"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "22/22"
  priority          = 1
  security_group_id = alicloud_security_group.bad.id
  cidr_ip           = "0.0.0.0/0"
}
