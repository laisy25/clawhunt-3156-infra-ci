# 会员空间平台 · 基础设施 CI（terraform fmt / validate / tflint / checkov + dev plan 评论）

本仓库对应工单 **S2-INFRA-014**：给 `infra/**` 建立一条「合并前必过」的基础设施流水线。
不执行 `apply`，`prod` 不在 CI 中 plan，云凭据只从 GitHub Environments `dev` 的 secrets 注入。

## 1. 流水线做什么

| 作业 | 触发 | 内容 |
| --- | --- | --- |
| `fmt` | PR / push main，路径命中 `infra/**` | `terraform fmt -check -recursive -diff`，不合格即失败 |
| `validate` | 依赖 `fmt` | 矩阵 `envs/dev`、`envs/test`、`envs/prod` 各自 `terraform init -backend=false` + `terraform validate` |
| `tflint` | 依赖 `fmt` | 内置 terraform ruleset（`preset = recommended`）+ 命名/必填 provider/未使用声明规则 |
| `checkov` | 依赖 `fmt` | 自定义策略 + 固定版本；对象存储公共读写、数据库公网、安全组 `0.0.0.0/0` 入站，任一命中即失败 |
| `plan` | 仅 `pull_request`，`environment: dev` | `terraform plan`（dev）→ `terraform show -json` → 摘要脚本 → 单条 PR 评论 upsert |

`permissions` 固定为 `contents: read` + `pull-requests: write`；所有第三方 action 固定到 commit SHA。

## 2. 目录结构

```
.github/workflows/infra-ci.yml   # 流水线定义
.tflint.hcl                      # TFLint 配置（含 alicloud ruleset 缺口说明）
.checkov.yaml                    # checkov 配置：白名单三条高危策略，soft-fail: false
checkov/policies/
  alicloud_controls.py           # 三条判定的纯 Python 逻辑（可单测）
  ckv_oss_public.py              # CKV_ALI_OSS_PUBLIC
  ckv_db_public.py               # CKV_ALI_DB_PUBLIC
  ckv_sg_open_ingress.py         # CKV_ALI_SG_OPEN_INGRESS
infra/envs/{dev,test,prod}/      # 三套环境（VPC / 交换机 / 安全组 / OSS / RDS）
scripts/plan_summary.py          # plan JSON → 只含数量与资源地址的 Markdown
scripts/plan_comment.py          # PR 评论 upsert（marker 命中则 PATCH，否则 POST）
tests/                           # pytest：结构断言 + 策略单测 + 假 GitHub API 端到端
docs/                            # 运行报告与 tflint 缺口说明
evidence/                        # 本地与 CI 实跑记录
```

## 3. 运行与测试（本地）

```bash
# 单元与结构测试（不需要云凭据、不需要 terraform 也能跑；装了 terraform 会额外跑 fmt 用例）
python -m pytest

# 基础设施三件套（需要 terraform 1.9+ / tflint 0.53 / checkov 3.2+）
terraform fmt -check -recursive infra
for env in dev test prod; do
  (cd infra/envs/$env && terraform init -backend=false && terraform validate)
done
tflint --init --config .tflint.hcl && (cd infra && tflint --recursive --config ../.tflint.hcl)
checkov --config-file .checkov.yaml --directory infra --external-checks-dir checkov/policies

# plan 摘要与评论（不写 GitHub 时可 --dry-run 打印）
terraform -chdir=infra/envs/dev plan -out=tfplan.bin
terraform -chdir=infra/envs/dev show -json tfplan.bin > plan.json
python scripts/plan_summary.py --plan plan.json --out summary.md --environment dev
GH_TOKEN=... PR_NUMBER=1 GITHUB_REPOSITORY=o/r python scripts/plan_comment.py \
  --body-file summary.md --marker '<!-- infra-ci-plan -->'
```

`pytest` 里 `RUN_TERRAFORM_VALIDATE=1` 会额外跑三套环境的 `init -backend=false` + `validate`（需要联网下载 provider）。

## 4. 凭据与权限（最小权限）

- `plan` 作业只在 `environment: dev` 下运行，读取 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` / `ALICLOUD_REGION`（可选 `ALICLOUD_SECURITY_TOKEN`）。
- 建议为客户账号建一个 **RAM 子账号**：只读 + plan 所需（`ecs:Describe*`、`vpc:Describe*`、`rds:Describe*`、`oss:List*` 等），不给写权限；`prod` 不放任何凭据到 CI。
- 仓库级 `GITHUB_TOKEN` 只用内置权限，不额外签发 PAT。
- 本地与 CI 都不提交 `*.tfvars`、state、plan 文件（见 `.gitignore`）。

## 5. 新增安全规则

1. 在 `checkov/policies/alicloud_controls.py` 加纯函数判定（便于单测）；
2. 在 `checkov/policies/ckv_*.py` 加 `BaseResourceCheck` 包装；
3. 把新 ID 加进 `.checkov.yaml` 的 `check:` 白名单；
4. 在 `tests/test_checkov_policies.py` 加正负例，`tests/fixtures/` 放负例 HCL。

## 6. 已知取舍

- **TFLint 阿里云 ruleset**：官方未发布（两个候选仓库均 404），社区唯一同名仓库为新建 0 star 项目，不引入 CI。alicloud 资源的三条硬性规则改由 checkov 自定义策略强制；官方 ruleset 发布后按 `docs/tflint-alicloud.md` 一行开关接入。
- **state 后端**：本单不落地具体后端，三套环境统一 `-backend=false`；接入客户账号时用 `-backend-config` 注入 OSS 后端，工作流无需改动。
- **plan 范围**：只 plan dev；prod 的变更走人工审批与独立发布流水线（不在本单范围）。

## 7. 对接点（供后续工单）

| 对接点 | 约定 |
| --- | --- |
| 状态后端 | `infra/envs/<env>/backend.tf`（本单未落地），`terraform init -backend-config=...` |
| 网络/安全组 ID | 输出 `vpc_id`、`app_security_group_id`，供应用层工单引用 |
| 数据库连接 | 输出 `database_endpoint`；连接串由应用侧从环境变量注入，不进代码与评论 |
| 对象存储 | 输出 `assets_bucket`，ACL 固定 private，版本化 + AES256 |
| CI 凭据 | GitHub Environments `dev` secrets；prod 不注入 |

## 8. 验证记录

- 本地：`python -m pytest` → `78 passed, 1 skipped`（见 `evidence/tests.txt`）；terraform 三环境 validate、tflint、checkov 正负例输出见 `evidence/`。
- CI：真实 GitHub Actions 运行记录见 `docs/run-report.md`（含 fmt 失败、0.0.0.0/0 被 checkov 拦下、同一 PR 评论更新三组证据）。
