# 会员空间平台 · dev 环境基础设施
# 只声明数据面资源；本单不执行 apply，prod 也不在 CI 中 plan。
terraform {
  required_version = ">= 1.9.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 1.230"
    }
  }
}

locals {
  name_prefix = "member-space-dev"
  vpc_cidr    = "10.20.0.0/16"
  app_cidr    = "10.20.1.0/24"
  data_cidr   = "10.20.2.0/24"
  # 运维/应用内网段：所有入站白名单都落在这里，不出现 0.0.0.0/0 入站
  ops_cidr = "10.20.0.0/16"
}

resource "alicloud_vpc" "main" {
  vpc_name   = local.name_prefix
  cidr_block = local.vpc_cidr
}

resource "alicloud_vswitch" "app" {
  vswitch_name = "${local.name_prefix}-app"
  vpc_id       = alicloud_vpc.main.id
  cidr_block   = local.app_cidr
  zone_id      = var.zone_id
}

resource "alicloud_vswitch" "data" {
  vswitch_name = "${local.name_prefix}-data"
  vpc_id       = alicloud_vpc.main.id
  cidr_block   = local.data_cidr
  zone_id      = var.zone_id
}

resource "alicloud_security_group" "app" {
  security_group_name = "${local.name_prefix}-app"
  vpc_id              = alicloud_vpc.main.id
  description         = "会员空间平台 dev 应用层安全组：仅内网入站"
}

resource "alicloud_security_group" "data" {
  security_group_name = "${local.name_prefix}-data"
  vpc_id              = alicloud_vpc.main.id
  description         = "会员空间平台 dev 数据层安全组：只接受应用层"
}

resource "alicloud_security_group_rule" "app_https_from_ops" {
  type              = "ingress"
  ip_protocol       = "tcp"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "443/443"
  priority          = 1
  security_group_id = alicloud_security_group.app.id
  cidr_ip           = local.ops_cidr
}

resource "alicloud_security_group_rule" "db_postgres_from_app" {
  type              = "ingress"
  ip_protocol       = "tcp"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "5432/5432"
  priority          = 2
  security_group_id = alicloud_security_group.data.id
  cidr_ip           = local.app_cidr
}

resource "alicloud_security_group_rule" "app_egress" {
  type              = "egress"
  ip_protocol       = "all"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "-1/-1"
  priority          = 1
  security_group_id = alicloud_security_group.app.id
  cidr_ip           = "0.0.0.0/0"
}

resource "alicloud_oss_bucket" "assets" {
  bucket = "${local.name_prefix}-assets"

  versioning {
    status = "Enabled"
  }

  server_side_encryption_rule {
    sse_algorithm = "AES256"
  }

  lifecycle_rule {
    id      = "expire-old-builds"
    enabled = true
    prefix  = "builds/"

    expiration {
      days = 30
    }
  }

  tags = {
    Project     = "member-space"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}

resource "alicloud_db_instance" "main" {
  engine                   = "PostgreSQL"
  engine_version           = "16.0"
  instance_type            = "pg.n2.2c.2m"
  instance_storage         = 50
  instance_name            = "${local.name_prefix}-pg"
  vswitch_id               = alicloud_vswitch.data.id
  security_ips             = [local.ops_cidr]
  security_group_ids       = [alicloud_security_group.data.id]
  instance_charge_type     = "Postpaid"
  db_instance_storage_type = "cloud_essd"
  deletion_protection      = false

  tags = {
    Project     = "member-space"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}

resource "alicloud_db_database" "member_space" {
  instance_id    = alicloud_db_instance.main.id
  data_base_name = "member_space"
  character_set  = "UTF8"
}

resource "alicloud_oss_bucket_acl" "assets_acl" {
  bucket = alicloud_oss_bucket.assets.bucket
  acl    = "private"
}

resource "alicloud_security_group_rule" "app_metrics_from_ops" {
  type              = "ingress"
  ip_protocol       = "tcp"
  nic_type          = "intranet"
  policy            = "accept"
  port_range        = "9100/9100"
  priority          = 3
  security_group_id = alicloud_security_group.app.id
  cidr_ip           = local.ops_cidr
}
