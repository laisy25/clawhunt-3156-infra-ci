#!/usr/bin/env python3
"""在 PR 上「只维护一条」plan 摘要评论：marker 命中则 PATCH，否则 POST。

只依赖标准库（不像第三方 action 那样需要额外信任面），并支持
GITHUB_API_URL 覆盖，便于在测试里指向本地假 GitHub API 做端到端验证。

用法：
    GH_TOKEN=... PR_NUMBER=12 GITHUB_REPOSITORY=o/r \\
      python3 scripts/plan_comment.py --body-file summary.md \\
      --marker '<!-- infra-ci-plan -->'
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_API = "https://api.github.com"
PER_PAGE = 100
MAX_PAGES = 10


def _request(method, url, token, payload=None, timeout=20):
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "infra-ci-plan-comment/1.0",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw) if raw.strip() else {}


def request_with_retry(method, url, token, payload=None, attempts=3, sleep=2.0):
    last = None
    for index in range(attempts):
        try:
            return _request(method, url, token, payload)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (429, 500, 502, 503, 504) or index == attempts - 1:
                raise
        except urllib.error.URLError as exc:
            last = exc
            if index == attempts - 1:
                raise
        time.sleep(sleep * (index + 1))
    raise last  # pragma: no cover


def list_comments(api, repo, pr, token):
    comments = []
    for page in range(1, MAX_PAGES + 1):
        url = f"{api}/repos/{repo}/issues/{pr}/comments?per_page={PER_PAGE}&page={page}"
        chunk = request_with_retry("GET", url, token)
        if not isinstance(chunk, list):
            break
        comments.extend(chunk)
        if len(chunk) < PER_PAGE:
            break
    return comments


def find_marked(comments, marker):
    for comment in comments:
        if marker in (comment.get("body") or ""):
            return comment
    return None


def upsert(api, repo, pr, token, body, marker):
    comments = list_comments(api, repo, pr, token)
    existing = find_marked(comments, marker)
    if existing:
        comment_id = existing.get("id")
        updated = request_with_retry(
            "PATCH", f"{api}/repos/{repo}/issues/comments/{comment_id}", token,
            {"body": body},
        )
        return "updated", comment_id, len(comments), updated
    created = request_with_retry(
        "POST", f"{api}/repos/{repo}/issues/{pr}/comments", token, {"body": body},
    )
    return "created", created.get("id"), len(comments), created


def main(argv=None):
    parser = argparse.ArgumentParser(description="PR plan 摘要评论 upsert")
    parser.add_argument("--body-file", required=True)
    parser.add_argument("--marker", default="<!-- infra-ci-plan -->")
    parser.add_argument("--pr", default=os.environ.get("PR_NUMBER", ""))
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--api", default=os.environ.get("GITHUB_API_URL", DEFAULT_API))
    parser.add_argument("--token", default=os.environ.get("GH_TOKEN", ""))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if not args.pr or not args.repo:
        print("不是 PR 场景（PR_NUMBER/GITHUB_REPOSITORY 为空），跳过评论", file=sys.stderr)
        return 0
    if not args.token and not args.dry_run:
        print("缺少 GH_TOKEN，无法写 PR 评论", file=sys.stderr)
        return 1

    body = open(args.body_file, encoding="utf-8").read()
    if args.marker not in body:
        body = f"{args.marker}\n{body}"

    if args.dry_run:
        print(body)
        return 0

    action, comment_id, scanned, payload = upsert(
        args.api.rstrip("/"), args.repo, args.pr, args.token, body, args.marker
    )
    html_url = (payload or {}).get("html_url", "")
    print(f"{action} comment {comment_id}（扫描 {scanned} 条已有评论）{html_url}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(f"plan comment: {action} (#{comment_id})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
