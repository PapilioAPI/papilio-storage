from __future__ import annotations

from collections.abc import Generator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from papilio_files.storage.s3 import S3Storage

import os
from uuid import uuid4

import pytest


@pytest.fixture
def s3() -> Generator[S3Storage, None, None]:
    url = os.getenv("PAPILIO_TEST_S3_URL")
    if not url:
        pytest.skip("Run scripts/test-s3.sh for MinIO")
    from papilio_files.storage.s3 import S3Storage

    bucket = "files-" + uuid4().hex
    with S3Storage.connect(
        bucket,
        endpoint_url=url,
        region_name="us-east-1",
        aws_access_key_id="minioadmin",
        aws_secret_access_key="minioadmin",
        part_size=5 * 1024**2,
    ) as store:
        store.native.create_bucket(Bucket=bucket)
        try:
            yield store
        finally:
            store.delete_many([obj.key for obj in store.list()])
            store.native.delete_bucket(Bucket=bucket)


def test_sync_round_trip(s3):
    s3.write("small", [b"ab", b"cd"])
    with s3.open("small", offset=1, length=2) as data:
        assert b"".join(data) == b"bc"
    assert s3.exists("small")


def test_sync_multipart(s3):
    s3.write("large", [b"x" * s3.part_size, b"end"])
    assert s3.head("large").size == s3.part_size + 3
    with s3.open("large", offset=s3.part_size) as data:
        assert b"".join(data) == b"end"


def test_server_copy(s3):
    from concurrent.futures import ThreadPoolExecutor

    data = b"z" * (11 * 1024**2)
    with ThreadPoolExecutor(2) as pool:
        s3.write("original", [data], executor=pool, concurrency=2, Metadata={"kind": "test"})
    s3.copy("original", "copy")
    assert s3.metadata("copy") == {"kind": "test"}
    s3.copy_from(s3.bucket, "copy", "parts", multipart=True)
    with s3.open("parts") as stream:
        assert b"".join(stream) == data
    assert not list(s3.multipart.pending())


def test_list_uploads(s3):
    upload = s3.multipart.begin("pending")
    try:
        assert [x.upload_id for x in s3.multipart.pending()] == [upload.upload_id]
    finally:
        upload.abort()


def test_bucket(s3):
    from papilio_files.storage.s3 import Buckets

    buckets = Buckets(s3.native)
    assert buckets.exists(s3.bucket)
    assert s3.bucket in list(buckets.names())
    buckets.set_tags(s3.bucket, {"test": "yes"})
    assert buckets.tags(s3.bucket) == {"test": "yes"}


def test_no_overwrite(s3):
    from papilio_files.tools.exceptions import AlreadyExistsExc

    s3.write("src", [b"new"])
    s3.write("dst", [b"old"])
    with pytest.raises(AlreadyExistsExc):
        s3.copy("src", "dst")
    with s3.open("dst") as data:
        assert b"".join(data) == b"old"


def test_ranges(s3):
    s3.write("chunks", [b"1234567"])
    assert list(s3.ranges("chunks", size=3)) == [b"123", b"456", b"7"]


def test_parallel_resume(s3):
    from concurrent.futures import ThreadPoolExecutor

    info = s3.write("chunks", [b"0123456789"])
    with ThreadPoolExecutor(2) as pool:
        parts = list(
            s3.download("chunks", offset=3, etag=info.etag, size=2, concurrency=2, executor=pool)
        )
    assert parts == [b"34", b"56", b"78", b"9"]


def test_checksums(s3):
    upload = s3.multipart.begin("checked", ChecksumAlgorithm="SHA256")
    receipt = upload.send(1, b"data")
    assert receipt.get("ChecksumSHA256")
    resumed = s3.multipart.resume("checked", upload.upload_id, checksum="SHA256")
    parts = resumed.parts()
    assert parts == [receipt]
    resumed.complete(parts)
    assert s3.head("checked").size == 4


def test_bucket_lifecycle(s3):
    from papilio_files.storage.s3 import Buckets

    buckets = Buckets(s3.native)
    buckets.set_lifecycle(
        s3.bucket,
        [
            {
                "ID": "test",
                "Status": "Enabled",
                "Filter": {"Prefix": "tmp/"},
                "Expiration": {"Days": 30},
            }
        ],
    )
    assert buckets.lifecycle(s3.bucket)[0]["ID"] == "test"
    buckets.set_lifecycle(s3.bucket, [])


def test_ordered_parallel_start(s3, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import closing
    from threading import Event

    s3.write("chunks", [b"abcdef"])
    release = Event()
    blocked = Event()
    read = s3.read_range

    def delayed(key, offset, length, **options):
        if offset == 2:
            blocked.set()
            assert release.wait(5)
        return read(key, offset, length, **options)

    monkeypatch.setattr(s3, "read_range", delayed)
    with (
        ThreadPoolExecutor(max_workers=2) as pool,
        closing(s3.download("chunks", size=2, concurrency=2, executor=pool)) as chunks,
    ):
        try:
            assert next(chunks) == b"ab"
            assert blocked.wait(2)
        finally:
            release.set()
        assert b"".join(chunks) == b"cdef"
