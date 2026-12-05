"""checkov 策略：对象存储 Bucket 不得公共读写。"""

from __future__ import annotations

import os
import sys

from checkov.common.models.enums import CheckCategories, CheckResult
from checkov.terraform.checks.resource.base_resource_check import BaseResourceCheck

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alicloud_controls import oss_bucket_is_public  # noqa: E402


class OSSBucketPublicAccess(BaseResourceCheck):
    def __init__(self):
        super().__init__(
            name="确保 OSS Bucket 不是公共读写（acl = private）",
            id="CKV_ALI_OSS_PUBLIC",
            categories=[CheckCategories.GENERAL_SECURITY],
            supported_resources=["alicloud_oss_bucket", "alicloud_oss_bucket_acl"],
        )

    def scan_resource_conf(self, conf):
        if oss_bucket_is_public(conf):
            return CheckResult.FAILED
        return CheckResult.PASSED


check = OSSBucketPublicAccess()
