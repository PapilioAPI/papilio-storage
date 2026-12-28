from collections.abc import AsyncGenerator, AsyncIterable
from contextlib import asynccontextmanager

from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc

from papilio_storage._info import ObjectInfo
from papilio_storage._range import check_range
from papilio_storage.aio._base import Storage


class MemoryStorage(Storage):
    def __init__(self):
        self._data: dict[str, bytes] = {}

    def _get(self, key: str, operation: str) -> bytes:
        try:
            return self._data[key]
        except KeyError as exc:
            raise NotFoundExc(backend="memory", operation=operation, key=key) from exc

    async def write(
        self, key: str, chunks: AsyncIterable[bytes], *, overwrite: bool = False
    ) -> ObjectInfo:
        data = b"".join([part async for part in chunks])
        if not overwrite and key in self._data:
            raise AlreadyExistsExc(backend="memory", operation="write", key=key)
        self._data[key] = data
        return ObjectInfo(key, len(data))

    @asynccontextmanager
    async def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AsyncGenerator[AsyncGenerator[bytes, None], None]:
        check_range(offset, length)
        data = self._get(key, "open")
        if offset and offset >= len(data):
            raise ValueError("Offset outside object")

        async def read() -> AsyncGenerator[bytes, None]:
            if data:
                yield data[offset : None if length is None else offset + length]

        yield read()

    async def head(self, key: str) -> ObjectInfo:
        data = self._get(key, "head")
        return ObjectInfo(key, len(data))

    async def delete(self, key: str) -> None:
        self._data.pop(key, None)

    async def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]:
        for key, data in self._data.copy().items():
            if key.startswith(prefix):
                yield ObjectInfo(key, len(data))
