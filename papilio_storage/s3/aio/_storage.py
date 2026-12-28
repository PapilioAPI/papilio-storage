from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncGenerator, AsyncIterable, Iterable
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any, Literal

from aiobotocore.session import AioSession, get_session
from anyio import CancelScope

from papilio_storage._info import ObjectInfo
from papilio_storage._range import CHUNK_SIZE
from papilio_storage.aio._base import Storage
from papilio_storage.s3._internal._exceptions import StorageExc, errors, translate
from papilio_storage.s3._internal._requests import Version, batches, info, read_options

from ._multipart import Uploader

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client
    from types_aiobotocore_s3.type_defs import ObjectLockRetentionTypeDef


class S3Storage(Storage):
    def __init__(self, client: S3Client, bucket: str, *, part_size: int = 8 * 1024**2):
        self.native = client
        self.bucket = bucket
        self.part_size = part_size
        self.multipart = Uploader(client, bucket, part_size)

    @classmethod
    @asynccontextmanager
    async def connect(
        cls,
        bucket: str,
        *,
        session: AioSession | None = None,
        part_size: int = 8 * 1024**2,
        **options: Any,
    ) -> AsyncGenerator[S3Storage, None]:
        sdk = session or get_session()
        async with sdk.create_client("s3", **options) as client:
            yield cls(client, bucket, part_size=part_size)

    async def write(
        self,
        key: str,
        chunks: AsyncIterable[bytes],
        *,
        overwrite: bool = False,
        concurrency: int = 1,
        **options: Any,
    ) -> ObjectInfo:
        result = await self.multipart.write(key, chunks, overwrite, options, concurrency)
        return result

    @asynccontextmanager
    async def open(
        self,
        key: str,
        *,
        offset: int = 0,
        length: int | None = None,
        version: str | None = None,
        if_match: str | None = None,
    ) -> AsyncGenerator[AsyncGenerator[bytes, None], None]:
        options = read_options(version, offset, length)
        if if_match is not None:
            options["IfMatch"] = if_match
        with translate("open", self.bucket, key):
            obj = await self.native.get_object(Bucket=self.bucket, Key=key, **options)
        body = obj["Body"]

        async def data() -> AsyncGenerator[bytes, None]:
            with translate("read", self.bucket, key):
                while part := await body.read(CHUNK_SIZE):
                    yield part

        async with body:
            yield data()

    async def head(self, key: str, *, version: str | None = None) -> ObjectInfo:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("head", self.bucket, key):
            obj = await self.native.head_object(Bucket=self.bucket, Key=key, **options)
        return ObjectInfo(
            key,
            obj["ContentLength"],
            obj.get("LastModified"),
            obj.get("ETag"),
            obj.get("VersionId"),
            obj.get("ContentType"),
        )

    async def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]:
        pages = self.native.get_paginator("list_objects_v2")
        with translate("list", self.bucket, prefix):
            async for page in pages.paginate(Bucket=self.bucket, Prefix=prefix):
                for item in page.get("Contents", []):
                    yield info(item)

    async def delete(self, key: str, *, version: str | None = None) -> None:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("delete", self.bucket, key):
            await self.native.delete_object(Bucket=self.bucket, Key=key, **options)

    async def delete_many(self, keys: Iterable[str]) -> dict[str, Exception]:
        failures: dict[str, Exception] = {}
        for batch in batches(keys):
            with translate("delete_many", self.bucket):
                result = await self.native.delete_objects(
                    Bucket=self.bucket,
                    Delete={"Objects": [{"Key": key} for key in batch], "Quiet": True},
                )
            for error in result.get("Errors", []):
                if "Key" not in error:
                    raise StorageExc(backend="s3", operation="delete_many", bucket=self.bucket)
                key = error["Key"]
                code = error.get("Code", "")
                failure = errors.get(code, StorageExc)
                failures[key] = failure(
                    backend="s3",
                    operation="delete_many",
                    bucket=self.bucket,
                    key=key,
                    native_code=code,
                )
        return failures

    async def presign(
        self,
        key: str,
        *,
        method: Literal["get_object", "put_object"] = "get_object",
        expires: int = 900,
    ) -> str:
        with translate("presign", self.bucket, key):
            url = await self.native.generate_presigned_url(
                method, Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires
            )
        return url

    async def tags(self, key: str, *, version: str | None = None) -> dict[str, str]:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("tags", self.bucket, key):
            result = await self.native.get_object_tagging(Bucket=self.bucket, Key=key, **options)
        return {tag["Key"]: tag["Value"] for tag in result["TagSet"]}

    async def set_tags(self, key: str, tags: dict[str, str], *, version: str | None = None) -> None:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("set_tags", self.bucket, key):
            if tags:
                await self.native.put_object_tagging(
                    Bucket=self.bucket,
                    Key=key,
                    Tagging={"TagSet": [{"Key": k, "Value": v} for k, v in tags.items()]},
                    **options,
                )
            else:
                await self.native.delete_object_tagging(Bucket=self.bucket, Key=key, **options)

    async def presign_post(self, key: str, *, expires: int = 900, **options: Any) -> dict[str, Any]:
        with translate("presign_post", self.bucket, key):
            result = await self.native.generate_presigned_post(
                Bucket=self.bucket, Key=key, ExpiresIn=expires, **options
            )
        return dict(result)

    async def presign_part(
        self, key: str, upload_id: str, number: int, *, expires: int = 900
    ) -> str:
        if not 1 <= number <= 10000:
            raise ValueError("Invalid part number")
        with translate("presign_part", self.bucket, key, number):
            url = await self.native.generate_presigned_url(
                "upload_part",
                Params={
                    "Bucket": self.bucket,
                    "Key": key,
                    "UploadId": upload_id,
                    "PartNumber": number,
                },
                ExpiresIn=expires,
            )
        return url

    def _same_location(self, other: Storage) -> bool:
        return (
            isinstance(other, S3Storage)
            and self.bucket == other.bucket
            and self.native.meta.endpoint_url == other.native.meta.endpoint_url
        )

    async def copy(
        self, source: str, target: str, *, to: Storage | None = None, overwrite: bool = False
    ) -> ObjectInfo:
        dest = self if to is None else to
        if isinstance(dest, S3Storage) and self.native is dest.native:
            result = await dest.copy_from(self.bucket, source, target, overwrite=overwrite)
        else:
            result = await super().copy(source, target, to=to, overwrite=overwrite)
        return result

    async def copy_from(
        self,
        bucket: str,
        source: str,
        target: str,
        *,
        overwrite: bool = False,
        multipart: bool = False,
        **options: Any,
    ) -> ObjectInfo:
        """Copy within one endpoint. A multipart copy uses destination upload options."""
        with translate("copy", self.bucket, target):
            origin = await self.native.head_object(Bucket=bucket, Key=source)
            size = origin["ContentLength"]
            etag = origin["ETag"]
            if not size and not overwrite:
                options.setdefault("Metadata", origin.get("Metadata", {}))
                if "ContentType" in origin:
                    options.setdefault("ContentType", origin["ContentType"])
                empty = await self.native.put_object(
                    Bucket=self.bucket, Key=target, Body=b"", IfNoneMatch="*", **options
                )
                return ObjectInfo(target, 0, etag=empty.get("ETag"), version=empty.get("VersionId"))
            if overwrite and (not size or (not multipart and size <= 5 * 1024**3)):
                result = await self.native.copy_object(
                    Bucket=self.bucket,
                    Key=target,
                    CopySource={"Bucket": bucket, "Key": source},
                    CopySourceIfMatch=etag,
                    **options,
                )
                return ObjectInfo(
                    target,
                    size,
                    etag=result["CopyObjectResult"].get("ETag"),
                    version=result.get("VersionId"),
                )
        step = max(self.part_size, (size + 9999) // 10000)
        options.setdefault("Metadata", origin.get("Metadata", {}))
        if "ContentType" in origin:
            options.setdefault("ContentType", origin["ContentType"])
        upload = await self.multipart.begin(target, **options)
        try:
            receipts = []
            for number, offset in enumerate(range(0, size, step), 1):
                receipt = await upload.copy_part(
                    number,
                    bucket,
                    source,
                    offset=offset,
                    length=min(step, size - offset),
                    etag=etag,
                )
                receipts.append(receipt)
            version = await upload.complete(receipts, overwrite=overwrite)
        except BaseException:
            with CancelScope(shield=True):
                await upload.abort()
            raise
        return ObjectInfo(target, size, version=version)

    async def metadata(self, key: str, *, version: str | None = None) -> dict[str, str]:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("metadata", self.bucket, key):
            result = await self.native.head_object(Bucket=self.bucket, Key=key, **options)
        return result.get("Metadata", {})

    async def checksums(self, key: str) -> dict[str, str]:
        with translate("checksums", self.bucket, key):
            data = await self.native.head_object(
                Bucket=self.bucket, Key=key, ChecksumMode="ENABLED"
            )
        return {
            name: str(value)
            for name, value in data.items()
            if name.startswith("Checksum") and name != "ChecksumType"
        }

    async def ranges(
        self, key: str, *, size: int | None = None, version: str | None = None
    ) -> AsyncGenerator[bytes, None]:
        """Read a fixed object revision in bounded HTTP ranges."""
        step = self.part_size if size is None else size
        if step <= 0:
            raise ValueError("Expected positive range size")
        obj = await self.head(key, version=version)
        for offset in range(0, obj.size, step):
            length = min(step, obj.size - offset)
            async with self.open(
                key, offset=offset, length=length, version=obj.version, if_match=obj.etag
            ) as data:
                async for piece in data:
                    yield piece

    async def read_range(
        self, key: str, offset: int, length: int, *, etag: str, version: str | None = None
    ) -> bytes:
        async with self.open(
            key, offset=offset, length=length, version=version, if_match=etag
        ) as stream:
            data = b"".join([part async for part in stream])
        if len(data) != length:
            raise StorageExc(backend="s3", operation="short_read", key=key, bucket=self.bucket)
        return data

    async def download(
        self,
        key: str,
        *,
        offset: int = 0,
        etag: str | None = None,
        version: str | None = None,
        size: int | None = None,
        concurrency: int = 1,
    ) -> AsyncGenerator[bytes, None]:
        """Yield ordered parts. Resume from a byte offset only with a pinned revision."""
        from papilio_files.tools.exceptions import ObjectChangedExc

        step = self.part_size if size is None else size
        if concurrency < 1 or step < 1 or offset < 0:
            raise ValueError("Invalid transfer limits")
        if offset and not (etag or version):
            raise ValueError("Resume requires an ETag or version")
        obj = await self.head(key, version=version)
        if not obj.etag or (etag and obj.etag != etag):
            raise ObjectChangedExc(backend="s3", operation="download", key=key, bucket=self.bucket)
        if offset > obj.size:
            raise ValueError("Offset outside object")

        if concurrency == 1:
            for pos in range(offset, obj.size, step):
                data = await self.read_range(
                    key, pos, min(step, obj.size - pos), etag=obj.etag, version=obj.version
                )
                yield data
            return
        pending: deque[asyncio.Task[bytes]] = deque()
        try:
            for pos in range(offset, obj.size, step):
                part = self.read_range(
                    key, pos, min(step, obj.size - pos), etag=obj.etag, version=obj.version
                )
                pending.append(asyncio.create_task(part))
                if len(pending) == concurrency:
                    yield await pending.popleft()
            while pending:
                yield await pending.popleft()
        finally:
            for task in pending:
                task.cancel()
            if pending:
                with CancelScope(shield=True):
                    await asyncio.gather(*pending, return_exceptions=True)

    async def retention(self, key: str, *, version: str | None = None) -> dict[str, Any]:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("retention", self.bucket, key):
            result = await self.native.get_object_retention(Bucket=self.bucket, Key=key, **options)
        return dict(result.get("Retention", {}))

    async def set_retention(
        self, key: str, *, version: str | None = None, retention: ObjectLockRetentionTypeDef
    ) -> None:
        options: Version = {} if version is None else {"VersionId": version}
        with translate("set_retention", self.bucket, key):
            await self.native.put_object_retention(
                Bucket=self.bucket, Key=key, Retention=retention, **options
            )
