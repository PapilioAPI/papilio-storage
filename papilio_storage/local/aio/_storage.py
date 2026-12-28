from collections.abc import AsyncGenerator, AsyncIterable
from contextlib import asynccontextmanager, closing
from pathlib import Path

from anyio import CancelScope
from anyio.to_thread import run_sync

from ..._info import ObjectInfo
from ...aio._base import Storage
from .._internal._exceptions import translate
from .._internal._paths import writer
from .._storage import LocalStorage as Disk
from ._paths import LocalDir, entries


class LocalStorage(Storage):
    def __init__(self, root: str | Path):
        self.directory = LocalDir(root)
        self._disk = Disk(root)

    def _same_location(self, other: Storage) -> bool:
        return isinstance(other, LocalStorage) and self.directory.root == other.directory.root

    async def write(
        self,
        key: str,
        chunks: AsyncIterable[bytes],
        *,
        overwrite: bool = False,
        parents: bool = False,
    ) -> ObjectInfo:
        dest = writer(self.directory.root, key, overwrite, parents)
        file = await run_sync(dest.__enter__)
        size = 0
        try:
            async for part in chunks:
                with translate("write", key):
                    size += await run_sync(file.write, part)
        except BaseException as exc:
            with CancelScope(shield=True):
                await run_sync(dest.__exit__, type(exc), exc, exc.__traceback__)
            raise
        with CancelScope(shield=True):
            await run_sync(dest.__exit__, None, None, None)
        return ObjectInfo(key, size)

    @asynccontextmanager
    async def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AsyncGenerator[AsyncGenerator[bytes, None], None]:
        source = self._disk.open(key, offset=offset, length=length)
        stream = await run_sync(source.__enter__)

        async def data() -> AsyncGenerator[bytes, None]:
            while part := await run_sync(next, stream, None):
                yield part

        try:
            yield data()
        finally:
            with CancelScope(shield=True):
                await run_sync(source.__exit__, None, None, None)

    async def head(self, key: str) -> ObjectInfo:
        info = await run_sync(self._disk.head, key)
        return info

    async def delete(self, key: str) -> None:
        await run_sync(self._disk.delete, key)

    async def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]:
        with closing(self._disk.list(prefix)) as items:
            async for item in entries(items):
                yield item
