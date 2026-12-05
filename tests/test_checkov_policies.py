"""检查策略单测：三条高危规则各自的命中/放行，以及仓库现状的自检。"""

from __future__ import annotations

import pytest

from alicloud_controls import (
    db_instance_exposes_public,
    evaluate,
    oss_bucket_is_public,
    security_group_rule_opens_world,
)
from conftest import ROOT, infra_env_dirs, parse_hcl_blocks, read_text


@pytest.mark.parametrize("acl", ["public-read", "public-read-write", "PUBLIC-READ"])
def test_public_bucket_acl_fails(acl):
    assert oss_bucket_is_public({"acl": [acl]}) is True


@pytest.mark.parametrize("acl", ["private", None])
def test_private_or_unset_bucket_acl_passes(acl):
    conf = {} if acl is None else {"acl": [acl]}
    assert oss_bucket_is_public(conf) is False


@pytest.mark.parametrize("cidrs", [["0.0.0.0/0"], ["10.20.0.0/16", "0.0.0.0/0"], ["::/0"]])
def test_db_with_public_whitelist_fails(cidrs):
    assert db_instance_exposes_public({"security_ips": cidrs}) is True


@pytest.mark.parametrize(
    "conf",
    [
        {"security_ips": ["10.20.0.0/16"]},
        {"security_ip_list": ["172.16.0.0/12"]},
        {},
    ],
)
def test_db_private_whitelist_passes(conf):
    assert db_instance_exposes_public(conf) is False


@pytest.mark.parametrize(
    "conf",
    [
        {"type": ["ingress"], "cidr_ip": ["0.0.0.0/0"]},
        {"cidr_ip": ["0.0.0.0/0"]},  # 缺省 type 视为 ingress
        {"type": ["ingress"], "ipv6_cidr_ip": ["::/0"]},
    ],
)
def test_open_ingress_fails(conf):
    assert security_group_rule_opens_world(conf) is True


@pytest.mark.parametrize(
    "conf",
    [
        {"type": ["ingress"], "cidr_ip": ["10.20.0.0/16"]},
        {"type": ["egress"], "cidr_ip": ["0.0.0.0/0"]},
        {"type": ["ingress"], "cidr_ip": ["10.0.0.0/8"]},
    ],
)
def test_scoped_ingress_or_egress_passes(conf):
    assert security_group_rule_opens_world(conf) is False


def test_evaluate_dispatches_by_resource_type():
    assert evaluate("alicloud_oss_bucket_acl", {"acl": ["public-read"]}) is True
    assert evaluate("alicloud_db_instance", {"security_ips": ["0.0.0.0/0"]}) is True
    assert evaluate("alicloud_security_group_rule", {"cidr_ip": ["0.0.0.0/0"]}) is True
    assert evaluate("alicloud_vpc", {"cidr_block": ["0.0.0.0/0"]}) is False


@pytest.mark.parametrize("env_dir", infra_env_dirs(), ids=lambda p: p.name)
def test_shipped_infra_has_no_high_risk_hits(env_dir):
    """仓库里三套环境的实际配置必须通过同样的三条检查。"""
    text = (env_dir / "main.tf").read_text(encoding="utf-8")
    blocks = parse_hcl_blocks(text)
    assert blocks, f"{env_dir.name} 未解析到任何资源"
    hits = [
        (rtype, rname)
        for rtype, rname, conf in blocks
        if evaluate(rtype, conf)
    ]
    assert hits == [], f"{env_dir.name} 命中高危配置：{hits}"


def test_repo_every_ingress_rule_is_scoped():
    for env_dir in infra_env_dirs():
        blocks = parse_hcl_blocks((env_dir / "main.tf").read_text(encoding="utf-8"))
        ingress = [conf for rtype, _, conf in blocks if rtype == "alicloud_security_group_rule"
                   and str((conf.get("type") or ["ingress"])[0]) == "ingress"]
        assert ingress, f"{env_dir.name} 缺少入站规则"
        for conf in ingress:
            assert "0.0.0.0/0" not in (conf.get("cidr_ip") or [])


def test_prod_hardening_flags():
    prod = read_text("infra/envs/prod/main.tf")
    assert "deletion_protection      = true" in prod
    assert "acl    = \"private\"" in prod


def test_policy_wrappers_cover_all_sensitive_resource_types():
    """包装层必须把资源类型挂全，否则 checkov 不会对 bucket_acl 等资源执行检查。"""
    wrappers = {
        "ckv_oss_public.py": ["alicloud_oss_bucket", "alicloud_oss_bucket_acl"],
        "ckv_db_public.py": ["alicloud_db_instance", "alicloud_rds_instance"],
        "ckv_sg_open_ingress.py": ["alicloud_security_group_rule",
                                   "alicloud_ecs_security_group_rule"],
    }
    for filename, resources in wrappers.items():
        text = read_text(f"checkov/policies/{filename}")
        for resource in resources:
            assert resource in text, f"{filename} 未支持 {resource}"


def test_policies_dir_is_importable_by_checkov():
    """checkov 的 external-checks-dir 只加载带 __init__.py 的目录。"""
    import os

    assert (ROOT / "checkov" / "policies" / "__init__.py").is_file()
    assert os.path.getsize(ROOT / "checkov" / "policies" / "__init__.py") >= 0


def test_checkov_config_allowlist_covers_custom_and_builtin_rules():
    config = read_text(".checkov.yaml")
    for check_id in ("CKV_ALI_OSS_PUBLIC", "CKV_ALI_DB_PUBLIC",
                     "CKV_ALI_SG_OPEN_INGRESS", "CKV_ALI_9", "CKV_ALI_2"):
        assert check_id in config
    # checkov 的 check/--check 是逗号分隔字符串；写成 YAML 列表会被当成不存在的单个 ID，
    # 结果是「零检查运行、永远通过」——必须在配置里保持字符串形式
    assert "check: CKV_ALI_OSS_PUBLIC,CKV_ALI_DB_PUBLIC" in config
