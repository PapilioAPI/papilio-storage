from collections.abc import AsyncGenerator

import pytest

from papilio_files.storage.aio import Storages
from papilio_files.storage.local.aio import LocalStorage
from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc

pytestmark = pytest.mark.anyio


async def test_range(store, source):
    await store.write("data", source(b"abc", b"de"))
    async with store.open("data", offset=1, length=3) as data:
        assert b"".join([part async for part in data]) == b"bcd"


async def test_create_only(store, source):
    await store.write("a", source(b"abcd"))
    with pytest.raises(AlreadyExistsExc) as error:
        await store.write("a", source(b""))
    assert error.value.key == "a"
    assert (await store.head("a")).size == 4


async def test_missing(store):
    assert not await store.exists("secret")
    with pytest.raises(NotFoundExc) as error:
        await store.head("secret")
    assert "secret" not in str(error.value)
    assert error.value.__cause__ is not None


async def test_failed_stream_preserves_target(store, source):
    async def fail() -> AsyncGenerator[bytes, None]:
        yield b"x"
        raise RuntimeError("interrupted")

    await store.write("a", source(b"original"))
    with pytest.raises(RuntimeError, match="interrupted"):
        await store.write("a", fail(), overwrite=True)
    assert (await store.head("a")).size == 8
    assert [item.key async for item in store.list()] == ["a"]


async def test_destinations(tmp_path, source):
    first = LocalStorage(tmp_path)
    second = LocalStorage(tmp_path / "second")
    await second.directory.create()
    async with Storages({"one": first, "two": second}) as stores:
        await stores.get("one").write("x", source(b"abc"))
        await first.copy("x", "y", to=stores.get("two"))
    assert await second.exists("y")
    assert not await second.exists("x")
    assert await first.delete_many(["x", "missing"]) == {}


async def test_cancel_write(store, source):
    import asyncio

    ready = asyncio.Event()

    async def stalled() -> AsyncGenerator[bytes, None]:
        yield b"partial"
        ready.set()
        await asyncio.Event().wait()

    await store.write("existing", source(b"initial"))
    task = asyncio.create_task(store.write("existing", stalled(), overwrite=True))
    try:
        await asyncio.wait_for(ready.wait(), timeout=5)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    async with store.open("existing") as stream:
        assert b"".join([part async for part in stream]) == b"initial"
