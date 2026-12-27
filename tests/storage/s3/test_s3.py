from collections.abc import AsyncGenerator

import pytest

from papilio_files.storage.local.aio import LocalStorage
from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc

pytestmark = pytest.mark.anyio


async def test_upload_and_presign(remote, source):
    import aiohttp

    await remote.write("k", source(b"data"))
    url = await remote.presign("k")
    async with aiohttp.ClientSession() as session, session.get(url) as response:
        assert await response.read() == b"data"


async def test_missing(remote):
    with pytest.raises(NotFoundExc) as exc:
        await remote.head("missing")
    assert exc.value.bucket == remote.bucket
    assert exc.value.request_id


async def test_copy_range(remote, source, tmp_path):
    size = remote.multipart.part_size
    await remote.write("large", source(b"x" * size, b"end"))
    async with remote.open("large", offset=size - 1, length=3) as stream:
        assert b"".join([data async for data in stream]) == b"xen"
    await remote.copy("large", "download", to=LocalStorage(tmp_path))
    assert (tmp_path / "download").stat().st_size == size + 3


@pytest.mark.parametrize("size", [1, 5 * 1024**2])
async def test_no_overwrite(remote, source, size):
    await remote.write("key", source(b"original"))
    with pytest.raises(AlreadyExistsExc):
        await remote.write("key", source(b"a" * size))
    assert (await remote.head("key")).size == 8


async def test_manual_resume(remote):
    upload = await remote.multipart.begin("key")
    receipt = await upload.send(1, b"payload")
    resumed = remote.multipart.resume("key", upload.upload_id)
    parts = await resumed.parts()
    assert parts == [receipt]
    await resumed.complete(parts)
    assert (await remote.head("key")).size == 7


async def test_abort(remote):
    async def fail() -> AsyncGenerator[bytes, None]:
        yield b"x" * remote.multipart.part_size
        raise RuntimeError("failed")

    with pytest.raises(RuntimeError, match="failed"):
        await remote.write("x", fail())
    uploads = await remote.native.list_multipart_uploads(Bucket=remote.bucket)
    assert not uploads.get("Uploads")


async def test_bulk_delete(remote, source):
    await remote.write("1000", source())
    assert await remote.delete_many(str(i) for i in range(1001)) == {}
    assert not await remote.exists("1000")


async def test_two_buckets_one_client(remote, source):
    from papilio_files.storage.s3.aio import S3Storage

    other = S3Storage(remote.native, remote.bucket + "-other")
    await other.native.create_bucket(Bucket=other.bucket)
    try:
        await remote.write("key", source(b"payload"))
        await remote.copy("key", "key", to=other)
        await remote.delete("key")
        assert (await other.head("key")).size == 7
    finally:
        await other.delete("key")
        await other.native.delete_bucket(Bucket=other.bucket)


async def test_versions(remote, source):
    from papilio_files.storage.s3.aio import Buckets, S3Storage, versions

    bucket = remote.bucket + "-versions"
    admin = Buckets(remote.native)
    await admin.create(bucket)
    store = S3Storage(remote.native, bucket)
    await admin.versioning(bucket, enabled=True)
    try:
        original = await store.write("x", source(b"abc"))
        await store.write("x", source(b"update"), overwrite=True)
        assert (await store.head("x", version=original.version)).size == 3
        assert sorted([v.size async for v in versions(store.native, bucket)]) == [3, 6]
    finally:
        async for item in versions(store.native, bucket):
            await store.delete(item.key, version=item.version)
        await admin.delete(bucket)


async def test_tags(remote, source):
    await remote.write("tagged", source(b"abc"), ContentType="text/plain")
    await remote.set_tags("tagged", {"lang": "en"})
    assert await remote.tags("tagged") == {"lang": "en"}
    await remote.set_tags("tagged", {})
    assert await remote.tags("tagged") == {}
    assert (await remote.head("tagged")).content_type == "text/plain"


async def test_signed_post(remote):
    post = await remote.presign_post("upload")
    assert post["fields"]["key"] == "upload"


@pytest.mark.anyio
async def test_remote_copy(remote, source):
    data = b"x" * (11 * 1024**2)
    await remote.write("source", source(data), concurrency=2)
    await remote.copy("source", "copy")
    await remote.copy_from(remote.bucket, "copy", "parts", multipart=True)
    assert (await remote.head("parts")).size == len(data)


@pytest.mark.anyio
async def test_ranges(remote, source):
    await remote.write("chunks", source(b"1234567"))
    assert [part async for part in remote.ranges("chunks", size=3)] == [b"123", b"456", b"7"]


async def test_cancel_pending_upload(remote):
    import asyncio

    ready = asyncio.Event()

    async def stalled() -> AsyncGenerator[bytes, None]:
        yield bytes(remote.part_size)
        yield bytes(remote.part_size)
        ready.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(remote.write("cancelled", stalled(), concurrency=2))
    try:
        await asyncio.wait_for(ready.wait(), timeout=15)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert not await remote.exists("cancelled")
    assert [upload async for upload in remote.multipart.pending()] == []


async def test_changed_object_range(remote, source):
    from papilio_files.tools.exceptions import ObjectChangedExc

    await remote.write("revision", source(b"first"))
    chunks = remote.ranges("revision", size=2)
    assert await anext(chunks) == b"fi"
    await remote.write("revision", source(b"other"), overwrite=True)
    with pytest.raises(ObjectChangedExc):
        await anext(chunks)


async def test_parallel_resume(remote, source):
    info = await remote.write("chunks", source(b"0123456789"))
    parts = [
        part
        async for part in remote.download("chunks", offset=3, etag=info.etag, size=2, concurrency=2)
    ]
    assert parts == [b"34", b"56", b"78", b"9"]


async def test_checksums(remote):
    upload = await remote.multipart.begin("checked", ChecksumAlgorithm="SHA256")
    receipt = await upload.send(1, b"content")
    assert receipt.get("ChecksumSHA256")
    await upload.complete([receipt])
    assert (await remote.head("checked")).size == 7


async def test_download_first_range_before_slow_second(remote, source, monkeypatch):
    import asyncio
    from contextlib import aclosing

    await remote.write("ordered", source(b"abcdef"))
    read = remote.read_range
    waiting = asyncio.Event()
    cancelled = asyncio.Event()

    async def delayed(key, offset, length, **options):
        if offset == 2:
            waiting.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        result = await read(key, offset, length, **options)
        return result

    monkeypatch.setattr(remote, "read_range", delayed)
    async with (
        asyncio.timeout(5),
        aclosing(remote.download("ordered", size=2, concurrency=2)) as chunks,
    ):
        assert await anext(chunks) == b"ab"
        assert waiting.is_set()
    assert cancelled.is_set()


async def test_mid_download_change(remote, source):
    from papilio_files.tools.exceptions import ObjectChangedExc

    await remote.write("key", source(b"original"))
    stream = remote.download("key", size=2, concurrency=2)
    assert await anext(stream) == b"or"
    await remote.write("key", source(b"replaced"), overwrite=True)
    with pytest.raises(ObjectChangedExc):
        async for _ in stream:
            pass
