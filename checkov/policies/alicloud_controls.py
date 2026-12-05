"""三条基础设施安全判定的纯逻辑，不 import checkov，方便 pytest 直接单测。

对应的 checkov 策略包装在同目录 ckv_*.py，CI 里由
`checkov --external-checks-dir checkov/policies` 加载。
"""

from __future__ import annotations

# OSS Bucket 的公共读写 ACL
PUBLIC_ACLS = {"public-read", "public-read-write", "public-read-write"}

# 表示"任何地址"的 CIDR
UNRESTRICTED_CIDRS = {"0.0.0.0/0", "::/0", "0.0.0.0", "::"}

# 数据库允许公网访问的属性名（不同 provider 版本命名不同，一并覆盖）
DB_PUBLIC_KEYS = ("security_ips", "security_ip_list", "security_ips_list")


def first_value(value):
    """checkov 把每个属性包成 list；取第一个值，兼容标量与 None。"""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def all_values(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def oss_bucket_is_public(conf):
    """对象存储 Bucket / Bucket ACL 是否被设为公共读写。未声明 acl 时按私有处理。"""
    acl = first_value(conf.get("acl"))
    if acl is None:
        return False
    return str(acl).strip().lower() in PUBLIC_ACLS


def db_instance_exposes_public(conf):
    """数据库实例的白名单里是否包含 0.0.0.0/0（即公网可连）。"""
    for key in DB_PUBLIC_KEYS:
        for cidr in all_values(conf.get(key)):
            if cidr.strip().lower() in UNRESTRICTED_CIDRS:
                return True
    return False


def security_group_rule_opens_world(conf):
    """安全组入站规则是否放开到 0.0.0.0/0 / ::/0。egress 不在此列。"""
    rule_type = str(first_value(conf.get("type", "ingress")) or "ingress").strip().lower()
    if rule_type != "ingress":
        return False
    for key in ("cidr_ip", "ipv6_cidr_ip"):
        for cidr in all_values(conf.get(key)):
            if cidr.strip().lower() in UNRESTRICTED_CIDRS:
                return True
    return False


def evaluate(resource_type, conf):
    """按资源类型分派；返回 True 表示命中高危。"""
    if resource_type in ("alicloud_oss_bucket", "alicloud_oss_bucket_acl"):
        return oss_bucket_is_public(conf)
    if resource_type in ("alicloud_db_instance", "alicloud_rds_instance"):
        return db_instance_exposes_public(conf)
    if resource_type in ("alicloud_security_group_rule", "alicloud_ecs_security_group_rule"):
        return security_group_rule_opens_world(conf)
    return False
