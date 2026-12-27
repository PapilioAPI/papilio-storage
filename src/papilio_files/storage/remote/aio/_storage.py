from collections.abc import AsyncGenerator, AsyncIterable
from contextlib import asynccontextmanager

from opendal import AsyncOperator

from papilio_files.storage._info import ObjectInfo, check_range
from papilio_files.storage.aio import Storage
from papilio_files.storage.remote._common import info, translate
from papilio_files.streams.aio import reader, spool
from papilio_files.tools.exceptions import NotFoundExc


class RemoteStorage(Storage):
    """Borrow an OpenDAL operator. Stage before opening a remote writer."""

    def __init__(self, operator: AsyncOperator, *, memory: int = 8 * 1024**2):
        self.native = operator
        self.memory = memory

    async def write(
        self, key: str, chunks: AsyncIterable[bytes], *, overwrite: bool = False
    ) -> ObjectInfo:
        size = 0
        async with spool(chunks, memory=self.memory) as src:
            with translate("write", key):
                async with await self.native.open(key, "wb" if overwrite else "xb") as file:
                    async for part in reader(src):
                        written = await file.write(part)
                        if written != len(part):
                            raise OSError("Short remote write")
                        size += written
        return ObjectInfo(key, size)

    @asynccontextmanager
    async def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AsyncGenerator[AsyncGenerator[bytes, None], None]:
        check_range(offset, length)
        with translate("open", key):
            async with await self.native.open(key, "rb") as file:
                if offset:
                    await file.seek(offset)

                async def data() -> AsyncGenerator[bytes, None]:
                    remaining = length
                    while remaining is None or remaining > 0:
                        chunk = await file.read(
                            262144 if remaining is None else min(remaining, 262144)
                        )
                        if not chunk:
                            break
                        yield chunk
                        if remaining is not None:
                            remaining -= len(chunk)

                yield data()

    async def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]:
        root = prefix.rpartition("/")[0]
        with translate("list", prefix):
            entries = await self.native.list(root + "/" if root else "", recursive=True)
            async for entry in entries:
                if entry.path.startswith(prefix) and entry.metadata.is_file:
                    yield info(entry.path, entry.metadata)

    async def head(self, key: str) -> ObjectInfo:
        with translate("head", key):
            meta = await self.native.stat(key)
        return info(key, meta)

    async def delete(self, key: str) -> None:
        try:
            with translate("delete", key):
                await self.native.delete(key)
        except NotFoundExc:
            return
