from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncGenerator, AsyncIterable
from typing import TYPE_CHECKING, Any

from anyio import CancelScope

from papilio_files.storage._info import ObjectInfo
from papilio_files.storage.s3._internal._exceptions import translate
from papilio_files.storage.s3._internal._requests import Condition, Part, receipt
from papilio_files.streams.aio import blocks

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client


class Multipart:
    def __init__(
        self,
        client: S3Client,
        bucket: str,
        key: str,
        upload_id: str,
        *,
        checksum: str | None = None,
    ):
        self.client = client
        self.bucket = bucket
        self.key = key
        self.upload_id = upload_id
        self.checksum = checksum

    async def send(self, number: int, data: bytes) -> Part:
        if not 1 <= number <= 10000:
            raise ValueError("S3 accepts part numbers 1 through 10000")
        params: dict[str, Any] = {"ChecksumAlgorithm": self.checksum} if self.checksum else {}
        with translate("upload_part", self.bucket, self.key, number):
            result = await self.client.upload_part(
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                PartNumber=number,
                Body=data,
                **params,
            )
        return receipt(number, result)

    async def copy_part(
        self, number: int, bucket: str, key: str, *, offset: int, length: int, etag: str
    ) -> Part:
        if not 1 <= number <= 10000 or offset < 0 or length <= 0:
            raise ValueError("Invalid part or byte range")
        with translate("copy_part", self.bucket, self.key, number):
            response = await self.client.upload_part_copy(
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                PartNumber=number,
                CopySource={"Bucket": bucket, "Key": key},
                CopySourceIfMatch=etag,
                CopySourceRange=f"bytes={offset}-{offset + length - 1}",
            )
        result = response["CopyPartResult"]
        if "ETag" not in result:
            raise ValueError("Missing copy receipt")
        return receipt(number, result)

    async def parts(self) -> list[Part]:
        result: list[Part] = []
        pages = self.client.get_paginator("list_parts")
        with translate("list_parts", self.bucket, self.key):
            async for page in pages.paginate(
                Bucket=self.bucket, Key=self.key, UploadId=self.upload_id
            ):
                for part in page.get("Parts", []):
                    if "PartNumber" not in part or "ETag" not in part:
                        raise ValueError("Incomplete part receipt")
                    result.append(receipt(part["PartNumber"], part))
        return result

    async def complete(self, parts: list[Part], *, overwrite: bool = False) -> str | None:
        ordered = sorted(parts, key=lambda p: p["PartNumber"])
        condition: Condition = {} if overwrite else {"IfNoneMatch": "*"}
        with translate("complete", self.bucket, self.key):
            result = await self.client.complete_multipart_upload(
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                MultipartUpload={"Parts": [{**part} for part in ordered]},
                **condition,
            )
        return result.get("VersionId")

    async def abort(self) -> None:
        with translate("abort", self.bucket, self.key):
            await self.client.abort_multipart_upload(
                Bucket=self.bucket, Key=self.key, UploadId=self.upload_id
            )


class Uploader:
    def __init__(self, client: S3Client, bucket: str, part_size: int):
        if not 5 * 1024**2 <= part_size <= 5 * 1024**3:
            raise ValueError("Expected 5 MiB to 5 GiB parts")
        self.client = client
        self.bucket = bucket
        self.part_size = part_size

    async def begin(self, key: str, **options: Any) -> Multipart:
        with translate("begin", self.bucket, key):
            result = await self.client.create_multipart_upload(
                Bucket=self.bucket, Key=key, **options
            )
        return self.resume(key, result["UploadId"], checksum=options.get("ChecksumAlgorithm"))

    def resume(self, key: str, upload_id: str, *, checksum: str | None = None) -> Multipart:
        return Multipart(self.client, self.bucket, key, upload_id, checksum=checksum)

    async def write(
        self,
        key: str,
        chunks: AsyncIterable[bytes],
        overwrite: bool,
        options: dict[str, Any],
        concurrency: int = 1,
    ) -> ObjectInfo:
        if concurrency < 1:
            raise ValueError("Invalid concurrency")
        stream = blocks(chunks, self.part_size)
        first = await anext(stream, b"")
        if len(first) < self.part_size:
            condition: Condition = {} if overwrite else {"IfNoneMatch": "*"}
            with translate("put", self.bucket, key):
                response = await self.client.put_object(
                    Bucket=self.bucket, Key=key, Body=first, **condition, **options
                )
            return ObjectInfo(
                key, len(first), etag=response.get("ETag"), version=response.get("VersionId")
            )
        upload = await self.begin(key, **options)
        pending: deque[asyncio.Task[Part]] = deque()
        try:
            parts = [await upload.send(1, first)]
            size = len(first)
            del first
            async for part in stream:
                size += len(part)
                number = len(parts) + len(pending) + 1
                if concurrency == 1:
                    parts.append(await upload.send(number, part))
                    continue
                pending.append(asyncio.create_task(upload.send(number, part)))
                if len(pending) >= concurrency:
                    parts.append(await pending.popleft())
            while pending:
                parts.append(await pending.popleft())
            version = await upload.complete(parts, overwrite=overwrite)
        except BaseException as failure:
            try:
                for task in pending:
                    task.cancel()
                with CancelScope(shield=True):
                    await asyncio.gather(*pending, return_exceptions=True)
                    await upload.abort()
            except Exception as cleanup:
                raise failure from cleanup
            raise
        return ObjectInfo(key, size, version=version)

    async def pending(self, prefix: str = "") -> AsyncGenerator[Multipart, None]:
        pages = self.client.get_paginator("list_multipart_uploads")
        with translate("list_uploads", self.bucket, prefix):
            async for page in pages.paginate(Bucket=self.bucket, Prefix=prefix):
                for item in page.get("Uploads", []):
                    if "Key" not in item or "UploadId" not in item:
                        raise ValueError("Incomplete upload")
                    yield self.resume(item["Key"], item["UploadId"])
