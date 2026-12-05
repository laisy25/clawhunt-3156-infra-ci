variable "zone_id" {
  description = "test 环境可用区；由环境变量 TF_VAR_zone_id 或 tfvars 注入"
  type        = string
  default     = "cn-hangzhou-h"
}
