# TFLint 配置
#
# 说明（重要，买家请看 docs/tflint-alicloud.md）：
# 阿里云官方尚未发布 TFLint ruleset——github.com/terraform-linters/tflint-ruleset-alicloud
# 与 github.com/aliyun/tflint-ruleset-alicloud 均为 404；GitHub 上唯一同名仓库是
# 2026-11 新建、0 star 的第三方仓库。把这种来源的二进制塞进 CI 是供应链风险，
# 因此本仓库启用内置的官方 terraform ruleset 做语言/模块级检查，
# 而 alicloud 资源的三条硬性规则（对象存储公共读写、数据库公网、安全组 0.0.0.0/0 入站）
# 由 checkov 自定义策略强制（见 checkov/policies 与 .checkov.yaml），
# 在 CI 中与 tflint 同一层级阻断合并。

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}

config {
  # 逐模块（envs/dev、envs/test、envs/prod）检查，不把三个环境混成一个模块
  call_module_type = "all"
  force            = false
}

# 官方 ruleset 一旦发布，去掉下面注释并把 version/source 换成官方值即可接入，
# 其余步骤（init → recursive）不用改：
#
# plugin "alicloud" {
#   enabled = true
#   version = "0.1.0"
#   source  = "github.com/aliyun/tflint-ruleset-alicloud"
# }
#
# 注：TFLint 会尝试初始化所有声明的插件（含 enabled = false），所以这里整块注释掉，
# 而不是声明一个装不上的插件，避免 CI 在 initialize plugins 阶段失败。

rule "terraform_required_version" {
  enabled = true
}

rule "terraform_required_providers" {
  enabled = true
}

rule "terraform_unused_declarations" {
  enabled = true
}

rule "terraform_documented_variables" {
  enabled = false
}

rule "terraform_naming_convention" {
  enabled = true
  format  = "snake_case"
}
