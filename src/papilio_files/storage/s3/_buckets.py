from __future__ import annotations

from collections.abc import Generator
from typing import TYPE_CHECKING, Any

from papilio_files.storage._info import ObjectInfo
from papilio_files.storage.s3._internal._exceptions import translate
from papilio_files.storage.s3._internal._requests import info

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client
    from mypy_boto3_s3.type_defs import (
        ObjectLockConfigurationTypeDef,
        ServerSideEncryptionConfigurationTypeDef,
    )


class Buckets:
    def __init__(self, client: S3Client):
        self.client = client

    def create(self, name: str, **options: Any) -> None:
        with translate("create_bucket", name):
            self.client.create_bucket(Bucket=name, **options)

    def delete(self, name: str) -> None:
        with translate("delete_bucket", name):
            self.client.delete_bucket(Bucket=name)

    def versioning(self, name: str, *, enabled: bool) -> None:
        with translate("versioning", name):
            self.client.put_bucket_versioning(
                Bucket=name,
                VersioningConfiguration={"Status": "Enabled" if enabled else "Suspended"},
            )

    def exists(self, name: str) -> bool:
        from papilio_files.tools.exceptions import NotFoundExc

        try:
            with translate("head_bucket", name):
                self.client.head_bucket(Bucket=name)
        except NotFoundExc:
            return False
        return True

    def names(self) -> Generator[str, None, None]:
        pages = self.client.get_paginator("list_buckets")
        with translate("list_buckets", ""):
            for page in pages.paginate():
                for bucket in page.get("Buckets", []):
                    if "Name" in bucket:
                        yield bucket["Name"]

    def tags(self, name: str) -> dict[str, str]:
        with translate("bucket_tags", name):
            result = self.client.get_bucket_tagging(Bucket=name)
        return {tag["Key"]: tag["Value"] for tag in result["TagSet"]}

    def set_tags(self, name: str, tags: dict[str, str]) -> None:
        with translate("set_bucket_tags", name):
            if tags:
                self.client.put_bucket_tagging(
                    Bucket=name,
                    Tagging={"TagSet": [{"Key": k, "Value": v} for k, v in tags.items()]},
                )
            else:
                self.client.delete_bucket_tagging(Bucket=name)

    def lifecycle(self, name: str) -> list[dict[str, Any]]:
        with translate("lifecycle", name):
            response = self.client.get_bucket_lifecycle_configuration(Bucket=name)
        return [dict(rule) for rule in response.get("Rules", [])]

    def set_lifecycle(self, name: str, rules: list[Any]) -> None:
        with translate("set_lifecycle", name):
            if rules:
                self.client.put_bucket_lifecycle_configuration(
                    Bucket=name, LifecycleConfiguration={"Rules": rules}
                )
            else:
                self.client.delete_bucket_lifecycle(Bucket=name)

    def encryption(self, name: str) -> dict[str, Any]:
        with translate("encryption", name):
            response = self.client.get_bucket_encryption(Bucket=name)
        return dict(response["ServerSideEncryptionConfiguration"])

    def set_encryption(
        self, name: str, configuration: ServerSideEncryptionConfigurationTypeDef
    ) -> None:
        with translate("set_encryption", name):
            self.client.put_bucket_encryption(
                Bucket=name, ServerSideEncryptionConfiguration=configuration
            )

    def object_lock(self, name: str) -> dict[str, Any]:
        with translate("object_lock", name):
            response = self.client.get_object_lock_configuration(Bucket=name)
        return dict(response.get("ObjectLockConfiguration", {}))

    def set_object_lock(self, name: str, configuration: ObjectLockConfigurationTypeDef) -> None:
        with translate("set_object_lock", name):
            self.client.put_object_lock_configuration(
                Bucket=name, ObjectLockConfiguration=configuration
            )


def versions(client: S3Client, bucket: str, prefix: str = "") -> Generator[ObjectInfo, None, None]:
    pages = client.get_paginator("list_object_versions")
    with translate("versions", bucket, prefix):
        for page in pages.paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get("Versions", []):
                yield info(item)


def delete_markers(
    client: S3Client, bucket: str, prefix: str = ""
) -> Generator[ObjectInfo, None, None]:
    pages = client.get_paginator("list_object_versions")
    with translate("delete_markers", bucket, prefix):
        for page in pages.paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get("DeleteMarkers", []):
                if "Key" not in item or "VersionId" not in item:
                    raise ValueError("Incomplete delete marker")
                yield ObjectInfo(
                    item["Key"], 0, item.get("LastModified"), version=item["VersionId"]
                )
