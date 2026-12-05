"""AC4 的核心单测：plan 摘要只含数量与地址，任何属性值都不得进评论。"""

from __future__ import annotations

import json

import pytest

from plan_summary import MARKER, classify, render, summarise


def change(address, actions):
    return {"address": address, "change": {"actions": actions}}


PLAN = {
    "format_version": "1.2",
    "terraform_version": "1.9.8",
    "resource_changes": [
        change("alicloud_vpc.main", ["create"]),
        change("alicloud_vswitch.app", ["create"]),
        change("alicloud_db_instance.main", ["create"]),
        change("alicloud_security_group_rule.app_egress", ["create"]),
        change("alicloud_oss_bucket_acl.assets_acl", ["create"]),
        change("alicloud_oss_bucket.assets", ["no-op"]),
        change("alicloud_db_database.member_space", ["delete", "create"]),
    ],
    "planned_values": {
        "root_module": {
            "resources": [
                {
                    "address": "alicloud_db_instance.main",
                    "values": {
                        "connection_string": "postgres://admin:S3cr3t-Passw0rd@10.20.2.9:5432/member_space",
                        "security_ips": ["10.20.0.0/16"],
                    },
                }
            ]
        }
    },
}


def test_counts_and_replace_detection():
    counts, rows = summarise(PLAN)
    assert counts == {"create": 5, "update": 0, "replace": 1, "delete": 0, "read": 0}
    assert ("alicloud_db_database.member_space", "replace") in rows
    assert len(rows) == 6


@pytest.mark.parametrize(
    "actions,expected",
    [
        (["create"], "create"),
        (["update"], "update"),
        (["delete"], "delete"),
        (["read"], "read"),
        (["no-op"], "no-op"),
        (["create", "delete"], "replace"),
        (["delete", "create"], "replace"),
        ([], "no-op"),
    ],
)
def test_classify(actions, expected):
    assert classify(actions) == expected


def test_render_has_marker_and_counts():
    body = render(PLAN, environment="dev", run_url="https://github.com/o/r/actions/runs/1")
    assert body.startswith(MARKER)
    assert "`dev`" in body
    assert "| 新增 create | 5 |" in body
    assert "| 替换 replace | 1 |" in body
    assert "alicloud_db_instance.main" in body


def test_render_does_not_leak_attribute_values():
    body = render(PLAN)
    for secret in ("S3cr3t", "postgres://", "Passw0rd", "10.20.2.9", "connection_string"):
        assert secret not in body
    # 也不应该把整个 plan JSON 塞进评论
    assert "planned_values" not in body


def test_render_empty_plan():
    body = render({"resource_changes": []})
    assert "无资源变化" in body
    assert "create" not in body.split("###")[1] or "无资源变化" in body


def test_render_truncates_long_address_list():
    plan = {
        "resource_changes": [
            change(f"alicloud_vswitch.s{index:03d}", ["create"]) for index in range(120)
        ]
    }
    body = render(plan)
    assert "资源地址（120）" in body
    assert "... 其余 40 项已省略" in body
    assert body.count("alicloud_vswitch.s") == 80


def test_json_payload_never_embedded():
    body = render(PLAN)
    assert json.dumps(PLAN["planned_values"])[:40] not in body
