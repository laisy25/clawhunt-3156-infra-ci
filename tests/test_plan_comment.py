"""AC3 的端到端单测：真实 HTTP 假 GitHub API，验证「一条评论被更新而非新增」。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from conftest import ROOT

SCRIPT = ROOT / "scripts" / "plan_comment.py"
MARKER = "<!-- infra-ci-plan -->"


class FakeGitHub:
    def __init__(self):
        self.comments = []
        self.calls = []
        self.next_id = 1000
        self.lock = threading.Lock()

    def handle(self, method, path, payload):
        with self.lock:
            self.calls.append((method, path))
            if method == "GET" and path.startswith("/repos/o/r/issues/12/comments"):
                return 200, self.comments
            if method == "POST" and path == "/repos/o/r/issues/12/comments":
                self.next_id += 1
                comment = {
                    "id": self.next_id,
                    "body": payload["body"],
                    "html_url": f"http://example.test/c/{self.next_id}",
                }
                self.comments.append(comment)
                return 201, comment
            if method == "PATCH" and path.startswith("/repos/o/r/issues/comments/"):
                comment_id = int(path.rsplit("/", 1)[1])
                for comment in self.comments:
                    if comment["id"] == comment_id:
                        comment["body"] = payload["body"]
                        return 200, comment
                return 404, {"message": "Not Found"}
            return 404, {"message": "Not Found"}


@pytest.fixture()
def fake_github():
    fake = FakeGitHub()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _respond(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length)) if length else None
            status, body = fake.handle(method, self.path, payload)
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self._respond("GET")

        def do_POST(self):
            self._respond("POST")

        def do_PATCH(self):
            self._respond("PATCH")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fake.base_url = f"http://127.0.0.1:{server.server_address[1]}"
    yield fake
    server.shutdown()
    server.server_close()


def run_comment(base_url, body_path, extra_env=None):
    env = dict(os.environ)
    env.update({
        "GH_TOKEN": "test-token",
        "PR_NUMBER": "12",
        "GITHUB_REPOSITORY": "o/r",
        "GITHUB_API_URL": base_url,
        "no_proxy": "127.0.0.1,localhost",
        "NO_PROXY": "127.0.0.1,localhost",
        "PYTHONIOENCODING": "utf-8",
    })
    env.pop("GITHUB_STEP_SUMMARY", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--body-file", str(body_path), "--marker", MARKER],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=60,
    )


def write_body(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_first_run_creates_single_comment(fake_github, tmp_path):
    body = write_body(tmp_path, "body.md", MARKER + "\n### plan create 9")
    result = run_comment(fake_github.base_url, body)
    assert result.returncode == 0, result.stderr
    assert len(fake_github.comments) == 1
    assert "created" in result.stdout


def test_second_run_updates_same_comment(fake_github, tmp_path):
    first = write_body(tmp_path, "v1.md", MARKER + "\n### plan create 9")
    second = write_body(tmp_path, "v2.md", MARKER + "\n### plan create 10 update 1")
    assert run_comment(fake_github.base_url, first).returncode == 0
    result = run_comment(fake_github.base_url, second)
    assert result.returncode == 0, result.stderr
    assert len(fake_github.comments) == 1, "同一 PR 只应保留一条 plan 评论"
    assert "update 1" in fake_github.comments[0]["body"]
    assert "updated" in result.stdout
    # 第二次调用必须先 GET 再 PATCH，而不是直接 POST
    assert any(method == "PATCH" for method, _ in fake_github.calls)


def test_unrelated_comments_are_preserved(fake_github, tmp_path):
    fake_github.comments.append({"id": 1, "body": "LGTM", "html_url": "u1"})
    fake_github.comments.append({"id": 2, "body": "<!-- other-bot -->\nhi", "html_url": "u2"})
    body = write_body(tmp_path, "body.md", f"{MARKER}\n### plan")
    assert run_comment(fake_github.base_url, body).returncode == 0
    assert len(fake_github.comments) == 3
    assert [c["id"] for c in fake_github.comments][:2] == [1, 2]


def test_marker_is_added_when_missing(fake_github, tmp_path):
    body = write_body(tmp_path, "body.md", "### plan without marker")
    assert run_comment(fake_github.base_url, body).returncode == 0
    assert fake_github.comments[0]["body"].startswith(MARKER)


def test_missing_pr_number_is_noop(fake_github, tmp_path):
    body = write_body(tmp_path, "body.md", f"{MARKER}\n### plan")
    result = run_comment(fake_github.base_url, body, {"PR_NUMBER": ""})
    assert result.returncode == 0
    assert fake_github.comments == []


def test_dry_run_prints_without_calling_api(fake_github, tmp_path):
    body = write_body(tmp_path, "body.md", MARKER + "\n### plan")
    env = dict(os.environ)
    env.update({
        "GH_TOKEN": "",
        "PR_NUMBER": "12",
        "GITHUB_REPOSITORY": "o/r",
        "GITHUB_API_URL": fake_github.base_url,
        "PYTHONIOENCODING": "utf-8",
    })
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--body-file", str(body), "--marker", MARKER,
         "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=60,
    )
    assert result.returncode == 0
    assert "### plan" in result.stdout
    assert fake_github.calls == []
