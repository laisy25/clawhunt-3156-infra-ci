"""checkov 策略：数据库实例不得允许公网连接。"""

from __future__ import annotations

import os
import sys

from checkov.common.models.enums import CheckCategories, CheckResult
from checkov.terraform.checks.resource.base_resource_check import BaseResourceCheck

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alicloud_controls import db_instance_exposes_public  # noqa: E402


class DatabasePublicAccess(BaseResourceCheck):
    def __init__(self):
        super().__init__(
            name="确保 RDS/数据库实例的白名单不含 0.0.0.0/0（不开放公网）",
            id="CKV_ALI_DB_PUBLIC",
            categories=[CheckCategories.NETWORKING],
            supported_resources=["alicloud_db_instance", "alicloud_rds_instance"],
        )

    def scan_resource_conf(self, conf):
        if db_instance_exposes_public(conf):
            return CheckResult.FAILED
        return CheckResult.PASSED


check = DatabasePublicAccess()
