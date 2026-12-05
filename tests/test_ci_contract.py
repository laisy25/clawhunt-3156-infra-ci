"""把「流程契约」写成用例：plan 只碰 dev、prod 永不 plan、评论只带地址不带属性。"""

from __future__ import annotations

import re

from conftest import jobs, load_workflow, read_text
from plan_summary import render


def test_plan_job_only_runs_on_pull_request():
    _, doc, triggers = load_workflow()
    assert "pull_request" in triggers
    assert jobs(doc)["plan"]["if"] == "github.event_name == 'pull_request'"


def test_no_apply_anywhere_in_pipeline():
    raw, _, _ = load_workflow()
    assert not re.search(r"\bterraform\s+apply\b", raw)


def test_summary_script_receives_only_plan_json_and_run_url():
    _, doc, _ = load_workflow()
    steps = jobs(doc)["plan"]["steps"]
    summary = [step for step in steps if "plan_summary.py" in step.get("run", "")][0]
    assert "plan.json" in summary["run"]
    assert "--run-url" in summary["run"]
    assert "ALICLOUD" not in (summary.get("env") or {})


def test_render_excludes_attribute_keys():
    body = render(
        {"resource_changes": [{"address": "alicloud_db_instance.main",
                               "change": {"actions": ["create"]}}]}
    )
    for forbidden in ("before", "after", "planned_values", "after_sensitive"):
        assert forbidden not in body


def test_repo_does_not_commit_state_or_plans():
    ignore = read_text(".gitignore")
    assert ".terraform/" in ignore
    assert "*.tfstate" in ignore
    assert "tfplan.bin" in ignore
