# 负例 fixture：公共读写 Bucket，checkov 必须失败
resource "alicloud_oss_bucket" "bad" {
  bucket = "fixture-public-bucket"
}

resource "alicloud_oss_bucket_acl" "bad_acl" {
  bucket = alicloud_oss_bucket.bad.bucket
  acl    = "public-read-write"
}
