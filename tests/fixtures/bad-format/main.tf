# 故意不格式化的 fixture：用于验证 fmt -check 会失败（AC1）
resource "alicloud_vpc" "bad" {
vpc_name="fixture-bad-format"
    cidr_block="10.99.0.0/16"
}
