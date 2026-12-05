"""checkov 策略：安全组不得存在 0.0.0.0/0 入站规则。"""

from __future__ import annotations

import os
import sys

from checkov.common.models.enums import CheckCategories, CheckResult
from checkov.terraform.checks.resource.base_resource_check import BaseResourceCheck

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alicloud_controls import security_group_rule_opens_world  # noqa: E402


class SecurityGroupOpenIngress(BaseResourceCheck):
    def __init__(self):
        super().__init__(
            name="确保安全组没有 0.0.0.0/0（或 ::/0）入站规则",
            id="CKV_ALI_SG_OPEN_INGRESS",
            categories=[CheckCategories.NETWORKING],
            supported_resources=["alicloud_security_group_rule", "alicloud_ecs_security_group_rule"],
        )

    def scan_resource_conf(self, conf):
        if security_group_rule_opens_world(conf):
            return CheckResult.FAILED
        return CheckResult.PASSED


check = SecurityGroupOpenIngress()
