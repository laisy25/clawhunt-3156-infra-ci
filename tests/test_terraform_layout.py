"""仓库布局与 Terraform 体检：环境齐全、无硬编码凭据、生产加固项到位。"""

from __future__ import annotations

import re

import pytest

from conftest import infra_env_dirs, read_text


def test_three_envs_have_full_module_files():
    names = [path.name for path in infra_env_dirs()]
    assert names == ["dev", "prod", "test"]
    for env_dir in infra_env_dirs():
        for filename in ("main.tf", "variables.tf", "outputs.tf", "terraform.tfvars.example"):
            assert (env_dir / filename).is_file(), f"{env_dir.name} 缺 {filename}"


def test_providers_are_pinned_and_backend_is_environment_specific():
    for env_dir in infra_env_dirs():
        main = (env_dir / "main.tf").read_text(encoding="utf-8")
        assert 'source  = "aliyun/alicloud"' in main
        assert 'version = "~> 1.230"' in main
        assert 'required_version = ">= 1.9.0"' in main
        # 本单不落地后端配置，由客户账号按环境注入；CI 一律 -backend=false
        assert "backend " not in main


def test_no_hardcoded_credentials_or_real_identifiers():
    pattern = re.compile(r"(access_key|secret_key|password|passwd)\s*=\s*\"")
    for env_dir in infra_env_dirs():
        for path in env_dir.glob("*.tf"):
            text = path.read_text(encoding="utf-8")
            assert not pattern.search(text), f"{path} 疑似硬编码凭据"
            assert "LTAI" not in text
        # 虚构数据：main.tf 必须用 member-space 前缀，且不出现真实客户名
        main = (env_dir / "main.tf").read_text(encoding="utf-8")
        assert "member-space" in main
        for real_name in ("阿里", "集团", "有限公司"):
            assert real_name not in main


def test_tags_mark_environment_and_managed_by():
    for env_dir in infra_env_dirs():
        main = (env_dir / "main.tf").read_text(encoding="utf-8")
        assert 'ManagedBy   = "terraform"' in main
        assert f'Environment = "{env_dir.name}"' in main


def test_object_storage_is_private_with_versioning_and_encryption():
    for env_dir in infra_env_dirs():
        main = (env_dir / "main.tf").read_text(encoding="utf-8")
        assert 'acl    = "private"' in main
        assert 'status = "Enabled"' in main
        assert 'sse_algorithm = "AES256"' in main


def test_tfvars_examples_are_not_real_secrets():
    for env_dir in infra_env_dirs():
        text = (env_dir / "terraform.tfvars.example").read_text(encoding="utf-8")
        assert "zone_id" in text
        assert "ACCESS_KEY" not in text
