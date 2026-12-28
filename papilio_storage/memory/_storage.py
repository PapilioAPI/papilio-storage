from collections.abc import Generator, Iterable
from contextlib import contextmanager

from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc

from papilio_storage._base import Storage
from papilio_storage._info import ObjectInfo
from papilio_storage._range import check_range


class MemoryStorage(Storage):
    def __init__(self):
        self._data: dict[str, bytes] = {}

    def _get(self, key: str, operation: str) -> bytes:
        try:
            return self._data[key]
        except KeyError as exc:
            raise NotFoundExc(backend="memory", operation=operation, key=key) from exc

    def write(self, key: str, chunks: Iterable[bytes], *, overwrite: bool = False) -> ObjectInfo:
        data = b"".join([part for part in chunks])
        if not overwrite and key in self._data:
            raise AlreadyExistsExc(backend="memory", operation="write", key=key)
        self._data[key] = data
        return ObjectInfo(key, len(data))

    @contextmanager
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> Generator[Generator[bytes, None, None], None, None]:
        check_range(offset, length)
        data = self._get(key, "open")
        if offset and offset >= len(data):
            raise ValueError("Offset outside object")

        def read() -> Generator[bytes, None, None]:
            if data:
                yield data[offset : None if length is None else offset + length]

        yield read()

    def head(self, key: str) -> ObjectInfo:
        data = self._get(key, "head")
        return ObjectInfo(key, len(data))

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    def list(self, prefix: str = "") -> Generator[ObjectInfo, None, None]:
        for key, data in self._data.copy().items():
            if key.startswith(prefix):
                yield ObjectInfo(key, len(data))
