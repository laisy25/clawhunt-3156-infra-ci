"""tflint 配置：启用内置 terraform ruleset；alicloud 规则缺口有据可查。"""

from __future__ import annotations

import re

import pytest

from conftest import ROOT, read_text


def test_terraform_ruleset_enabled_with_recommended_preset():
    config = read_text(".tflint.hcl")
    block = re.search(r'plugin\s+"terraform"\s*\{(.*?)\}', config, re.S)
    assert block, "缺 plugin \"terraform\" 块"
    body = block.group(1)
    assert "enabled = true" in body
    assert 'preset  = "recommended"' in body


def test_alicloud_ruleset_gap_is_declared_with_explicit_rationale():
    config = read_text(".tflint.hcl")
    # 接入位必须留出来（注释形式的 plugin 块），并写清关闭原因
    assert re.search(r"#\s*plugin\s+\"alicloud\"", config), "缺 alicloud 接入位"
    assert "官方尚未发布" in config
    assert "checkov" in config
    # 不能声明一个装不上的插件：TFLint 会初始化所有声明的 plugin 块并直接失败
    assert not re.search(r'^plugin\s+"alicloud"', config, re.M)
    gap_doc = (ROOT / "docs" / "tflint-alicloud.md").read_text(encoding="utf-8")
    for keyword in ("404", "checkov", "plugin \"alicloud\""):
        assert keyword in gap_doc


def test_call_module_type_instead_of_deprecated_module():
    config = read_text(".tflint.hcl")
    assert re.search(r'call_module_type\s*=\s*"all"', config)
    assert not re.search(r"^\s*module\s*=\s*true", config, re.M)


def test_required_rules_are_enabled():
    config = read_text(".tflint.hcl")
    for rule in ("terraform_required_version", "terraform_required_providers",
                 "terraform_unused_declarations"):
        block = re.search(rf'rule\s+"{rule}"\s*\{{(.*?)\}}', config, re.S)
        assert block, f"缺 {rule}"
        assert "enabled = true" in block.group(1)


def test_config_is_discoverable_from_infra_root():
    """tflint 在 infra/ 下递归执行，配置通过 --config 指向仓库根的 .tflint.hcl。"""
    assert (ROOT / ".tflint.hcl").is_file()
    assert (ROOT / "infra").is_dir()


@pytest.mark.skipif(not (ROOT / "tools" / "tflint.exe").exists() and not __import__("shutil").which("tflint"),
                    reason="本机没有 tflint 可执行文件")
def test_tflint_runs_clean_on_infra():
    import shutil
    import subprocess

    binary = shutil.which("tflint")
    result = subprocess.run(
        [binary, "--recursive", "--config", str(ROOT / ".tflint.hcl"), "--format", "compact"],
        cwd=ROOT / "infra", capture_output=True, text=True, timeout=180,
        env={**__import__("os").environ, "GITHUB_TOKEN": __import__("os").environ.get("GITHUB_TOKEN", "")},
    )
    assert result.returncode == 0, result.stdout + result.stderr
