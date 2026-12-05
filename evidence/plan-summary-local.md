<!-- infra-ci-plan -->
### infra-ci · `dev` terraform plan

| 动作 | 数量 |
| --- | --- |
| 新增 create | 12 |
| 修改 update | 0 |
| 替换 replace | 0 |
| 销毁 delete | 0 |
| 读取 read | 0 |
| **合计** | **12** |

<details><summary>资源地址（12）</summary>

```text
create   alicloud_db_database.member_space
create   alicloud_db_instance.main
create   alicloud_oss_bucket.assets
create   alicloud_oss_bucket_acl.assets_acl
create   alicloud_security_group.app
create   alicloud_security_group.data
create   alicloud_security_group_rule.app_egress
create   alicloud_security_group_rule.app_https_from_ops
create   alicloud_security_group_rule.db_postgres_from_app
create   alicloud_vpc.main
create   alicloud_vswitch.app
create   alicloud_vswitch.data
```

</details>

_仅汇总动作数量与资源地址，不包含任何属性值。_ · PR #1 · [运行记录](https://github.com/laisy25/clawhunt-3156-infra-ci/actions/runs/47489093944)
