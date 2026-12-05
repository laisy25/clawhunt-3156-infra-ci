"""pytest 公共工具：定位仓库、读 workflow、解析 HCL 子集。"""

from __future__ import annotations

import re
import shutil
import sys
import uuid
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]

for extra in (ROOT / "scripts", ROOT / "checkov" / "policies"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))


def read_text(rel_path):
    return (ROOT / rel_path).read_text(encoding="utf-8")


def load_workflow():
    raw = read_text(".github/workflows/infra-ci.yml")
    doc = yaml.safe_load(raw)
    # YAML 1.1 会把裸 on 解析成布尔 True
    triggers = doc.get("on", doc.get(True))
    return raw, doc, triggers


def jobs(doc):
    return doc.get("jobs") or {}


def all_steps(doc):
    for job_name, job in jobs(doc).items():
        for step in job.get("steps") or []:
            yield job_name, step


RESOURCE_RE = re.compile(r'resource\s+"([^"]+)"\s+"([^"]+)"\s*\{')
ATTR_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$")


def parse_hcl_blocks(text):
    """粗粒度解析 terraform 文件里的 resource 块，返回 [(type, name, conf)]。

    conf 的值按 checkov 的约定包成 list；只解析单行标量属性，够覆盖本仓库的
    安全相关属性（acl / type / cidr_ip / security_ips / port_range）。
    """
    blocks = []
    matches = list(RESOURCE_RE.finditer(text))
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[start:end]
        conf = {}
        for line in body.splitlines():
            attr = ATTR_RE.match(line)
            if not attr:
                continue
            key, raw_value = attr.group(1), attr.group(2)
            if raw_value.startswith("{"):
                continue
            if raw_value.startswith("["):
                inner = raw_value.strip("[]")
                values = [part.strip().strip('"') for part in inner.split(",") if part.strip()]
                conf[key] = values
            else:
                conf[key] = [raw_value.strip().strip('"')]
        blocks.append((match.group(1), match.group(2), conf))
    return blocks


def infra_env_dirs():
    base = ROOT / "infra" / "envs"
    return sorted(path for path in base.iterdir() if path.is_dir())


@pytest.fixture()
def workspace_tmp():
    """在仓库内建临时目录：Windows 的 %TEMP% 有时不给 terraform 写权限。"""
    base = ROOT / "tmp-tests"
    base.mkdir(exist_ok=True)
    target = base / uuid.uuid4().hex
    target.mkdir()
    try:
        yield target
    finally:
        shutil.rmtree(target, ignore_errors=True)
