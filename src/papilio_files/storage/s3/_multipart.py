from __future__ import annotations

from collections import deque
from collections.abc import Generator, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import TYPE_CHECKING, Any

from papilio_files.storage._info import ObjectInfo
from papilio_files.storage.s3._internal._exceptions import translate
from papilio_files.storage.s3._internal._requests import Condition, Part, receipt
from papilio_files.streams import blocks

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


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

    def send(self, number: int, data: bytes) -> Part:
        if not 1 <= number <= 10000:
            raise ValueError("S3 accepts part numbers 1 through 10000")
        params: dict[str, Any] = {"ChecksumAlgorithm": self.checksum} if self.checksum else {}
        with translate("upload_part", self.bucket, self.key, number):
            result = self.client.upload_part(
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                PartNumber=number,
                Body=data,
                **params,
            )
        return receipt(number, result)

    def copy_part(
        self, number: int, bucket: str, key: str, *, offset: int, length: int, etag: str
    ) -> Part:
        if not 1 <= number <= 10000 or offset < 0 or length <= 0:
            raise ValueError("Invalid part or byte range")
        with translate("copy_part", self.bucket, self.key, number):
            response = self.client.upload_part_copy(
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

    def parts(self) -> list[Part]:
        result: list[Part] = []
        pages = self.client.get_paginator("list_parts")
        with translate("list_parts", self.bucket, self.key):
            for page in pages.paginate(Bucket=self.bucket, Key=self.key, UploadId=self.upload_id):
                for part in page.get("Parts", []):
                    if "PartNumber" not in part or "ETag" not in part:
                        raise ValueError("Incomplete part receipt")
                    result.append(receipt(part["PartNumber"], part))
        return result

    def complete(self, parts: list[Part], *, overwrite: bool = False) -> str | None:
        ordered = sorted(parts, key=lambda p: p["PartNumber"])
        condition: Condition = {} if overwrite else {"IfNoneMatch": "*"}
        with translate("complete", self.bucket, self.key):
            result = self.client.complete_multipart_upload(
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                MultipartUpload={"Parts": [{**part} for part in ordered]},
                **condition,
            )
        return result.get("VersionId")

    def abort(self) -> None:
        with translate("abort", self.bucket, self.key):
            self.client.abort_multipart_upload(
                Bucket=self.bucket, Key=self.key, UploadId=self.upload_id
            )


class Uploader:
    def __init__(self, client: S3Client, bucket: str, part_size: int):
        if not 5 * 1024**2 <= part_size <= 5 * 1024**3:
            raise ValueError("Expected 5 MiB to 5 GiB parts")
        self.client = client
        self.bucket = bucket
        self.part_size = part_size

    def begin(self, key: str, **options: Any) -> Multipart:
        with translate("begin", self.bucket, key):
            result = self.client.create_multipart_upload(Bucket=self.bucket, Key=key, **options)
        return self.resume(key, result["UploadId"], checksum=options.get("ChecksumAlgorithm"))

    def resume(self, key: str, upload_id: str, *, checksum: str | None = None) -> Multipart:
        return Multipart(self.client, self.bucket, key, upload_id, checksum=checksum)

    def write(
        self,
        key: str,
        chunks: Iterable[bytes],
        overwrite: bool,
        options: dict[str, Any],
        executor: ThreadPoolExecutor | None = None,
        concurrency: int = 1,
    ) -> ObjectInfo:
        if concurrency < 1:
            raise ValueError("Invalid concurrency")
        if concurrency > 1 and executor is None:
            raise ValueError("Provide an executor for concurrent uploads")
        stream = blocks(chunks, self.part_size)
        first = next(stream, b"")
        if len(first) < self.part_size:
            condition: Condition = {} if overwrite else {"IfNoneMatch": "*"}
            with translate("put", self.bucket, key):
                response = self.client.put_object(
                    Bucket=self.bucket, Key=key, Body=first, **condition, **options
                )
            return ObjectInfo(
                key, len(first), etag=response.get("ETag"), version=response.get("VersionId")
            )
        upload = self.begin(key, **options)
        pending: deque[Future[Part]] = deque()
        try:
            parts = [upload.send(1, first)]
            size = len(first)
            del first
            for part in stream:
                size += len(part)
                number = len(parts) + len(pending) + 1
                if executor is None:
                    parts.append(upload.send(number, part))
                    continue
                pending.append(executor.submit(upload.send, number, part))
                if len(pending) >= concurrency:
                    parts.append(pending.popleft().result())
            while pending:
                parts.append(pending.popleft().result())
            version = upload.complete(parts, overwrite=overwrite)
        except BaseException as failure:
            try:
                for future in pending:
                    future.cancel()
                if pending:
                    from concurrent.futures import wait

                    wait(pending)
                upload.abort()
            except Exception as cleanup:
                raise failure from cleanup
            raise
        return ObjectInfo(key, size, version=version)

    def pending(self, prefix: str = "") -> Generator[Multipart, None, None]:
        pages = self.client.get_paginator("list_multipart_uploads")
        with translate("list_uploads", self.bucket, prefix):
            for page in pages.paginate(Bucket=self.bucket, Prefix=prefix):
                for item in page.get("Uploads", []):
                    if "Key" not in item or "UploadId" not in item:
                        raise ValueError("Incomplete upload")
                    yield self.resume(item["Key"], item["UploadId"])
