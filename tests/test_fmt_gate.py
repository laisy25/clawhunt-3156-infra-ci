"""AC1：格式不规范的 .tf 必须在 fmt 步骤失败；仓库现状必须干净。"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from conftest import ROOT

TERRAFORM = shutil.which("terraform")

pytestmark = pytest.mark.skipif(TERRAFORM is None, reason="本机没有 terraform 可执行文件")


def run_fmt(target, check=True):
    args = [TERRAFORM, "fmt"]
    if check:
        args.append("-check")
    args.extend(["-recursive", "-no-color", str(target)])
    return subprocess.run(args, capture_output=True, text=True, timeout=120,
                          env={**os.environ, "TF_IN_AUTOMATION": "true"})


def test_repo_infra_is_formatted():
    result = run_fmt(ROOT / "infra")
    assert result.returncode == 0, result.stdout + result.stderr


def test_unformatted_file_fails_fmt(workspace_tmp):
    source = ROOT / "tests" / "fixtures" / "bad-format" / "main.tf"
    target = workspace_tmp / "bad"
    target.mkdir()
    shutil.copy(source, target / "main.tf")
    result = run_fmt(target)
    assert result.returncode != 0, "格式错误必须让 fmt -check 失败"
    assert "main.tf" in result.stdout + result.stderr


def test_fmt_fix_then_check_passes(workspace_tmp):
    source = ROOT / "tests" / "fixtures" / "bad-format" / "main.tf"
    target = workspace_tmp / "fixable"
    target.mkdir()
    shutil.copy(source, target / "main.tf")
    assert run_fmt(target, check=False).returncode == 0
    assert run_fmt(target).returncode == 0


@pytest.mark.skipif(
    os.environ.get("RUN_TERRAFORM_VALIDATE") != "1",
    reason="设置 RUN_TERRAFORM_VALIDATE=1 才跑（需要下载 provider）",
)
def test_all_envs_validate():
    for env in ("dev", "test", "prod"):
        workdir = ROOT / "infra" / "envs" / env
        init = subprocess.run(
            [TERRAFORM, "init", "-backend=false", "-input=false", "-no-color"],
            cwd=workdir, capture_output=True, text=True, timeout=600,
            env={**os.environ, "TF_IN_AUTOMATION": "true"},
        )
        assert init.returncode == 0, f"{env} init 失败\n{init.stdout}\n{init.stderr}"
        validate = subprocess.run(
            [TERRAFORM, "validate", "-no-color"], cwd=workdir,
            capture_output=True, text=True, timeout=300,
            env={**os.environ, "TF_IN_AUTOMATION": "true"},
        )
        assert validate.returncode == 0, f"{env} validate 失败\n{validate.stdout}"
        assert "Success! The configuration is valid" in validate.stdout
