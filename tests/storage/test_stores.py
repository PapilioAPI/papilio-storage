from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import pytest

from papilio_files.storage.aio import Storages
from papilio_files.storage.memory.aio import MemoryStorage


@pytest.mark.anyio
async def test_ownership():
    closed = []

    @asynccontextmanager
    async def connection() -> AsyncGenerator[MemoryStorage, None]:
        try:
            yield MemoryStorage()
        finally:
            closed.append(True)

    borrowed = MemoryStorage()
    async with Storages({"borrowed": borrowed}) as stores:
        owned = await stores.enter("another", connection())
        assert stores.get("another") is owned
        with pytest.raises(KeyError):
            await stores.enter("another", connection())
    assert closed == [True]
    assert stores.get("borrowed") is borrowed
    with pytest.raises(KeyError):
        stores.get("another")
