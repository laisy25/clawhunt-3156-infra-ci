#!/usr/bin/env python3
"""把 `terraform show -json` 的计划结果渲染成 PR 评论正文。

只输出「动作计数 + 资源地址」，不输出任何属性值（plan JSON 里的
before/after/after_sensitive 一律不读），因此密码、密钥、连接串不会进评论。

用法：
    terraform show -json tfplan.bin > plan.json
    python3 scripts/plan_summary.py --plan plan.json --out summary.md \
        --environment dev --run-url https://github.com/o/r/actions/runs/123
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MARKER = "<!-- infra-ci-plan -->"
MAX_ADDRESSES = 80


def classify(actions):
    """把 terraform 的 actions 数组归一成 create/update/replace/delete/read。"""
    actions = list(actions or [])
    if "create" in actions and "delete" in actions:
        return "replace"
    if actions == ["create"]:
        return "create"
    if actions == ["update"]:
        return "update"
    if actions == ["delete"]:
        return "delete"
    if actions == ["read"]:
        return "read"
    if actions == ["no-op"] or not actions:
        return "no-op"
    if "create" in actions:
        return "create"
    if "update" in actions:
        return "update"
    if "delete" in actions:
        return "delete"
    return "no-op"


def summarise(plan):
    """返回 (counts, rows)。rows 是 (address, kind) 列表，不含任何属性。"""
    counts = {"create": 0, "update": 0, "replace": 0, "delete": 0, "read": 0}
    rows = []
    for change in plan.get("resource_changes") or []:
        kind = classify((change.get("change") or {}).get("actions"))
        if kind not in counts:
            continue
        address = str(change.get("address") or "").strip()
        if not address:
            continue
        counts[kind] += 1
        rows.append((address, kind))
    rows.sort()
    return counts, rows


def render(plan, environment="dev", run_url="", pr_number=""):
    counts, rows = summarise(plan)
    total = sum(counts.values())
    lines = [
        MARKER,
        f"### infra-ci · `{environment}` terraform plan",
        "",
    ]
    if total == 0:
        lines.append("无资源变化（plan 为空）。")
    else:
        lines.extend(
            [
                "| 动作 | 数量 |",
                "| --- | --- |",
                f"| 新增 create | {counts['create']} |",
                f"| 修改 update | {counts['update']} |",
                f"| 替换 replace | {counts['replace']} |",
                f"| 销毁 delete | {counts['delete']} |",
                f"| 读取 read | {counts['read']} |",
                f"| **合计** | **{total}** |",
                "",
                f"<details><summary>资源地址（{total}）</summary>",
                "",
                "```text",
            ]
        )
        for address, kind in rows[:MAX_ADDRESSES]:
            lines.append(f"{kind:<8} {address}")
        if len(rows) > MAX_ADDRESSES:
            lines.append(f"... 其余 {len(rows) - MAX_ADDRESSES} 项已省略")
        lines.extend(["```", "", "</details>"])
    lines.append("")
    meta = ["_仅汇总动作数量与资源地址，不包含任何属性值。_"]
    if pr_number:
        meta.append(f"PR #{pr_number}")
    if run_url:
        meta.append(f"[运行记录]({run_url})")
    lines.append(" · ".join(meta))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="terraform plan JSON -> PR 评论正文")
    parser.add_argument("--plan", required=True, help="terraform show -json 的输出文件")
    parser.add_argument("--out", required=True, help="写出的 Markdown 文件")
    parser.add_argument("--environment", default="dev")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--pr-number", default="")
    args = parser.parse_args(argv)

    plan_path = Path(args.plan)
    try:
        # utf-8-sig：容忍 Windows 上 `>` 重定向写出的 BOM
        plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"无法读取 plan JSON: {exc}", file=sys.stderr)
        return 1

    body = render(plan, environment=args.environment, run_url=args.run_url,
                  pr_number=args.pr_number)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(body)
    print(f"已写出 {out}（{len(body)} 字符，{sum(summarise(plan)[0].values())} 项变化）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
