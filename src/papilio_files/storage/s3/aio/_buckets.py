from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING, Any

from papilio_files.storage._info import ObjectInfo
from papilio_files.storage.s3._internal._exceptions import translate
from papilio_files.storage.s3._internal._requests import info

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client
    from types_aiobotocore_s3.type_defs import (
        ObjectLockConfigurationTypeDef,
        ServerSideEncryptionConfigurationTypeDef,
    )


class Buckets:
    def __init__(self, client: S3Client):
        self.client = client

    async def create(self, name: str, **options: Any) -> None:
        with translate("create_bucket", name):
            await self.client.create_bucket(Bucket=name, **options)

    async def delete(self, name: str) -> None:
        with translate("delete_bucket", name):
            await self.client.delete_bucket(Bucket=name)

    async def versioning(self, name: str, *, enabled: bool) -> None:
        with translate("versioning", name):
            await self.client.put_bucket_versioning(
                Bucket=name,
                VersioningConfiguration={"Status": "Enabled" if enabled else "Suspended"},
            )

    async def exists(self, name: str) -> bool:
        from papilio_files.tools.exceptions import NotFoundExc

        try:
            with translate("head_bucket", name):
                await self.client.head_bucket(Bucket=name)
        except NotFoundExc:
            return False
        return True

    async def names(self) -> AsyncGenerator[str, None]:
        pages = self.client.get_paginator("list_buckets")
        with translate("list_buckets", ""):
            async for page in pages.paginate():
                for bucket in page.get("Buckets", []):
                    if "Name" in bucket:
                        yield bucket["Name"]

    async def tags(self, name: str) -> dict[str, str]:
        with translate("bucket_tags", name):
            result = await self.client.get_bucket_tagging(Bucket=name)
        return {tag["Key"]: tag["Value"] for tag in result["TagSet"]}

    async def set_tags(self, name: str, tags: dict[str, str]) -> None:
        with translate("set_bucket_tags", name):
            if tags:
                await self.client.put_bucket_tagging(
                    Bucket=name,
                    Tagging={"TagSet": [{"Key": k, "Value": v} for k, v in tags.items()]},
                )
            else:
                await self.client.delete_bucket_tagging(Bucket=name)

    async def lifecycle(self, name: str) -> list[dict[str, Any]]:
        with translate("lifecycle", name):
            response = await self.client.get_bucket_lifecycle_configuration(Bucket=name)
        return [dict(rule) for rule in response.get("Rules", [])]

    async def set_lifecycle(self, name: str, rules: list[Any]) -> None:
        with translate("set_lifecycle", name):
            if rules:
                await self.client.put_bucket_lifecycle_configuration(
                    Bucket=name, LifecycleConfiguration={"Rules": rules}
                )
            else:
                await self.client.delete_bucket_lifecycle(Bucket=name)

    async def encryption(self, name: str) -> dict[str, Any]:
        with translate("encryption", name):
            response = await self.client.get_bucket_encryption(Bucket=name)
        return dict(response["ServerSideEncryptionConfiguration"])

    async def set_encryption(
        self, name: str, configuration: ServerSideEncryptionConfigurationTypeDef
    ) -> None:
        with translate("set_encryption", name):
            await self.client.put_bucket_encryption(
                Bucket=name, ServerSideEncryptionConfiguration=configuration
            )

    async def object_lock(self, name: str) -> dict[str, Any]:
        with translate("object_lock", name):
            response = await self.client.get_object_lock_configuration(Bucket=name)
        return dict(response.get("ObjectLockConfiguration", {}))

    async def set_object_lock(
        self, name: str, configuration: ObjectLockConfigurationTypeDef
    ) -> None:
        with translate("set_object_lock", name):
            await self.client.put_object_lock_configuration(
                Bucket=name, ObjectLockConfiguration=configuration
            )


async def versions(
    client: S3Client, bucket: str, prefix: str = ""
) -> AsyncGenerator[ObjectInfo, None]:
    pages = client.get_paginator("list_object_versions")
    with translate("versions", bucket, prefix):
        async for page in pages.paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get("Versions", []):
                yield info(item)


async def delete_markers(
    client: S3Client, bucket: str, prefix: str = ""
) -> AsyncGenerator[ObjectInfo, None]:
    pages = client.get_paginator("list_object_versions")
    with translate("delete_markers", bucket, prefix):
        async for page in pages.paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get("DeleteMarkers", []):
                if "Key" not in item or "VersionId" not in item:
                    raise ValueError("Incomplete delete marker")
                yield ObjectInfo(
                    item["Key"], 0, item.get("LastModified"), version=item["VersionId"]
                )
