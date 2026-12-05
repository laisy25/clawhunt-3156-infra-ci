# 运行报告 · S2-INFRA-014 基础设施 CI

仓库：https://github.com/laisy25/clawhunt-3156-infra-ci （公开，可直接看 Actions 记录与 PR 评论）

## 1. 真实 GitHub Actions 运行

| # | 场景 | 结论 | 运行链接 |
| --- | --- | --- | --- |
| PR #4 第 1 次推送 | fmt / validate(dev,test,prod) / tflint / checkov / dev plan 全链路 + 首次生成评论 | 全绿，评论 1 条，create=12 | https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47490519606 |
| PR #4 第 2 次推送 | 同一 PR 再推一次（新增 1 条内网入站规则） | 全绿，评论仍 1 条，create=13（更新而非新增） | https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47490746383 |
| PR #2（负例） | dev `main.tf` 故意破坏缩进 | `fmt` 失败（exit 3），其余作业因 needs 跳过 | https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47490349800 |
| PR #3（负例） | dev 增加 `cidr_ip = "0.0.0.0/0"` 的 22 端口入站 | `checkov` 失败（exit 1），命中 `CKV_ALI_SG_OPEN_INGRESS` 与内置 `CKV_ALI_2`，plan 未执行 | https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47490355672 |
| main 推送 | 合并后主分支自检（只跑 fmt/validate/tflint/checkov，不 plan） | 全绿 | https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47490302138 |

评论 id 与时间（`gh api repos/.../issues/4/comments`）：

- 第 1 次推送后：`id=7433618039`，`created_at=2026-12-05T06:46:08Z`，正文 `新增 create 12`
- 第 2 次推送后：同一条 `id=7433618039`，`updated_at=2026-12-05T06:48:23Z`，正文 `新增 create 13`
- 该 PR 评论总数：**1**

## 2. 本地实跑（Windows，terraform 1.9.8 / tflint 0.53.0 / checkov 3.4.14）

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| `python -m pytest` | 78 passed, 1 skipped | `evidence/tests.txt` |
| `terraform fmt -check -recursive infra` | exit 0 | `evidence/fmt.txt` |
| 未格式化 fixture 跑 fmt | exit 3（按预期失败） | `evidence/fmt-negative.txt` |
| 三环境 `init -backend=false` + `validate` | 三套均 `Success! The configuration is valid` | `evidence/validate.txt` |
| `tflint --recursive` | exit 0 | `evidence/tflint.txt` |
| checkov：`infra` | 29 passed / 0 failed | `evidence/checkov.txt` |
| checkov：`0.0.0.0/0` 入站 fixture | 2 failed（自定义 + 内置 CKV_ALI_2） | `evidence/checkov.txt` |
| checkov：公共读写 Bucket fixture | 1 failed（`CKV_ALI_OSS_PUBLIC`） | `evidence/checkov.txt` |
| checkov：数据库 `0.0.0.0/0` fixture | 1 failed（`CKV_ALI_DB_PUBLIC` + 内置 CKV_ALI_9） | `evidence/checkov.txt` |
| plan 摘要渲染 | 12 项 create，正文只含地址 | `evidence/plan-summary-local.md` |

## 3. 截图

- `evidence/screenshots/pr4-comment-updated.png`：PR #4 上唯一一条 plan 评论（第二次推送后 create=13）
- `evidence/screenshots/checkov-failed-sg.png`：PR #3 的 checkov 作业失败
- `evidence/screenshots/fmt-failed.png`：PR #2 的 fmt 作业失败
- `evidence/screenshots/green-run.png`：PR #4 全绿运行

## 4. 过程中的两个真实坑（已修，写进测试防回归）

1. **checkov 外部策略静默不加载**：`checkov/policies` 缺 `__init__.py` 时，checkov 会打一行 INFO 然后跳过整个目录；叠加 `check:` 白名单里写了不存在的 ID，结果是「零检查运行、流水线永远绿」。修复：补 `__init__.py`、`supported_resources` 补全 `alicloud_oss_bucket_acl`、白名单改成 checkov 期望的逗号分隔字符串，并在 `tests/test_checkov_policies.py` 里加断言（目录可加载/资源类型齐全/白名单字符串形态）。
2. **`.checkov.yaml` 编码**：checkov 用系统默认编码读配置，Windows 上遇到中文注释直接崩。配置改为英文注释（工作流与 README 仍为中文）。

## 5. 已知边界

- 计划中的 dev 云凭据使用占位值（客户账号尚未提供），因此 `terraform plan` 只生成「全量新建」计划；换成客户 RAM 子账号的只读凭据后，摘要会反映真实漂移。这一步不需要改工作流。
- `prod` 不 plan、不 apply；主分支自检也不 plan（只有 `pull_request` 事件跑 plan）。
- TFLint 阿里云 ruleset 官方未发布，详见 `docs/tflint-alicloud.md`。
