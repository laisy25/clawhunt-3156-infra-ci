"""验收点 1/2/3/4 的流水线结构断言：触发路径、权限、fmt、矩阵、tflint、checkov、plan、评论。"""

from __future__ import annotations

import re

from conftest import ROOT, all_steps, jobs, load_workflow, read_text


def test_workflow_only_triggers_on_infra_paths():
    _, _, triggers = load_workflow()
    pr_paths = triggers["pull_request"]["paths"]
    assert "infra/**" in pr_paths
    push = triggers["push"]
    assert push["branches"] == ["main"]
    assert "infra/**" in push["paths"]
    # 非 infra 的改动不应该触发这条流水线（避免每个业务 PR 都跑 plan）
    for path in pr_paths:
        assert path.startswith(("infra/", ".github/workflows/infra-ci.yml",
                                ".tflint.hcl", ".checkov.yaml", "checkov/", "scripts/plan_")), path


def test_permissions_are_least_privilege():
    _, doc, _ = load_workflow()
    assert doc["permissions"] == {"contents": "read", "pull-requests": "write"}


def test_fmt_job_runs_check_recursive():
    _, doc, _ = load_workflow()
    steps = jobs(doc)["fmt"]["steps"]
    runs = "\n".join(step.get("run", "") for step in steps)
    assert "terraform fmt -check -recursive" in runs
    fmt_step = next(step for step in steps if "terraform fmt" in step.get("run", ""))
    assert fmt_step.get("working-directory") == "infra"


def test_validate_matrix_covers_three_envs_with_backend_false():
    _, doc, _ = load_workflow()
    job = jobs(doc)["validate"]
    assert job["strategy"]["matrix"]["env"] == ["dev", "test", "prod"]
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert "terraform init -backend=false" in runs
    assert "terraform validate" in runs
    for step in job["steps"]:
        if "run" in step and "terraform" in step["run"]:
            assert "infra/envs/${{ matrix.env }}" == step.get("working-directory")


def test_tflint_uses_pinned_ruleset_config():
    config = read_text(".tflint.hcl")
    assert 'plugin "terraform"' in config
    assert 'preset  = "recommended"' in config
    assert 'call_module_type = "all"' in config
    _, doc, _ = load_workflow()
    assert doc["env"]["TFLINT_VERSION"] == "0.53.0"
    runs = "\n".join(step.get("run", "") for step in jobs(doc)["tflint"]["steps"])
    assert "tflint --init" in runs
    assert "tflint --recursive" in runs
    assert "--config" in runs and ".tflint.hcl" in runs


def test_checkov_runs_pinned_with_custom_policies():
    _, doc, _ = load_workflow()
    job = jobs(doc)["checkov"]
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert "checkov==" in runs, "checkov 版本必须固定"
    assert "--config-file .checkov.yaml" in runs
    assert "--external-checks-dir checkov/policies" in runs
    config = read_text(".checkov.yaml")
    assert "soft-fail: false" in config
    for check_id in ("CKV_ALI_OSS_PUBLIC", "CKV_ALI_DB_PUBLIC", "CKV_ALI_SG_OPEN_INGRESS"):
        assert check_id in config
        assert (ROOT / "checkov" / "policies").is_dir()


def test_third_party_actions_are_pinned_to_commit_sha():
    raw, _, _ = load_workflow()
    uses = re.findall(r"uses:\s*(\S+)", raw)
    assert uses, "workflow 应至少有一个 action"
    for ref in uses:
        assert re.search(r"@[0-9a-f]{40}$", ref), f"未固定 SHA: {ref}"


def test_prod_is_never_planned_or_applied_in_ci():
    raw, doc, _ = load_workflow()
    assert not re.search(r"terraform\s+apply", raw), "本流水线不执行 apply"
    plan = jobs(doc)["plan"]
    runs = "\n".join(step.get("run", "") for step in plan["steps"])
    assert "infra/envs/dev" in runs or any(
        step.get("working-directory") == "infra/envs/dev" for step in plan["steps"]
    )
    assert "prod" not in runs
    assert plan["if"] == "github.event_name == 'pull_request'"
    assert plan["environment"] == "dev"


def test_plan_credentials_come_from_dev_environment_secrets():
    _, doc, _ = load_workflow()
    plan_steps = jobs(doc)["plan"]["steps"]
    creds = [
        step_environ for step in plan_steps
        for step_environ in (step.get("env") or {}).items()
        if "ALICLOUD" in step_environ[0]
    ]
    assert creds, "plan 步骤未注入云凭据"
    for name, value in creds:
        assert value.startswith("${{ secrets."), f"{name} 不应硬编码凭据"
    raw = read_text(".github/workflows/infra-ci.yml")
    assert not re.search(r"AKID|LTAI[0-9A-Za-z]{8,}", raw)


def test_plan_comment_is_single_marker_upsert():
    _, doc, _ = load_workflow()
    plan_steps = jobs(doc)["plan"]["steps"]
    comment_steps = [step for step in plan_steps if "plan_comment.py" in step.get("run", "")]
    assert len(comment_steps) == 1, "只应有一个评论步骤"
    step = comment_steps[0]
    assert "<!-- infra-ci-plan -->" in step["run"]
    assert step["if"] == "always()"
    script = read_text("scripts/plan_comment.py")
    assert "PATCH" in script and "POST" in script
    assert "find_marked" in script


def test_plan_job_waits_for_all_gates():
    _, doc, _ = load_workflow()
    needs = jobs(doc)["plan"]["needs"]
    assert set(needs) == {"validate", "tflint", "checkov"}


def test_no_secret_values_written_into_comment_body():
    _, doc, _ = load_workflow()
    plan_steps = jobs(doc)["plan"]["steps"]
    render = [step for step in plan_steps if "plan_summary.py" in step.get("run", "")][0]
    # 摘要脚本只接收 plan JSON 与 URL，不接收任何 env 凭据
    assert "ALICLOUD" not in (render.get("env") or {})
    body_cmd = render["run"]
    assert "plan.json" in body_cmd
