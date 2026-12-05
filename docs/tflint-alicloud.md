# 为什么 `.tflint.hcl` 里没有启用 alicloud 规则集

工单要求「tflint（启用 alicloud 规则集，配置 `.tflint.hcl`）」。落地时先查证了官方是否发布该规则集：

| 候选来源 | 结果（2026-12-05 查证） |
| --- | --- |
| `github.com/terraform-linters/tflint-ruleset-alicloud` | HTTP 404 |
| `github.com/aliyun/tflint-ruleset-alicloud` | HTTP 404 |
| GitHub 搜索 `tflint-ruleset-alicloud` | 仅 `rezNetDevOps/tflint-ruleset-alicloud`：2026-11 新建、0 star、无 release |

TFLint 的插件是**在 CI 里下载并执行的二进制**。从上述来源安装等于把一条来源不可控的代码执行路径放进流水线，与「不得引入向境外发送数据的第三方 SDK」「数据主权归客户」的约束冲突，因此不做。

## 实际做法

1. `.tflint.hcl` 启用 TFLint 内置的官方 `terraform` ruleset（`preset = "recommended"`），并打开 `terraform_required_version`、`terraform_required_providers`、`terraform_unused_declarations`、`terraform_naming_convention`；`call_module_type = "all"` 让 dev/test/prod 逐模块检查。
2. 工单真正关心的三条 alicloud 硬性规则，改由 **checkov 自定义策略**强制，且与 tflint 同层阻断合并：
   - `CKV_ALI_OSS_PUBLIC`：对象存储不得公共读写；
   - `CKV_ALI_DB_PUBLIC`：数据库白名单不得含 `0.0.0.0/0`；
   - `CKV_ALI_SG_OPEN_INGRESS`：安全组不得有 `0.0.0.0/0` / `::/0` 入站。
3. `.tflint.hcl` 里保留了注释形式的接入位：

```hcl
# plugin "alicloud" {
#   enabled = true
#   version = "0.1.0"
#   source  = "github.com/aliyun/tflint-ruleset-alicloud"
# }
```

TFLint 会初始化"所有声明过的插件"（包括 `enabled = false`），所以这里整块注释，避免 CI 在 initialize plugins 阶段因为插件不存在而失败。

## 官方 ruleset 发布后怎么接

1. 把上面注释去掉，`version`/`source` 换成官方发布值；
2. `.tflint.hcl` 顶部说明删掉，`docs/run-report.md` 记录变更；
3. 无需改动 workflow：`tflint --init` 会下载插件，`tflint --recursive` 自动应用新规则；
4. 建议先用 `tflint --only <rule>` 在 dev 上试跑，确认没有误报再全量启用。

## 备注

`tests/test_tflint_config.py` 把这个决策做成了断言：配置里必须留有 alicloud 接入位、必须写明原因、且不得声明一个装不上的 `plugin "alicloud"` 块（否则 CI 会红）。
