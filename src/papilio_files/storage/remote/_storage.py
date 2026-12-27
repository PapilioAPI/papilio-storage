from collections.abc import Generator, Iterable
from contextlib import contextmanager

from opendal import Operator

from papilio_files.storage import Storage
from papilio_files.storage._info import ObjectInfo, check_range
from papilio_files.storage.remote._common import info, translate
from papilio_files.streams import reader, spool
from papilio_files.tools.exceptions import NotFoundExc


class RemoteStorage(Storage):
    """Borrow an OpenDAL operator. Stage before opening a remote writer."""

    def __init__(self, operator: Operator, *, memory: int = 8 * 1024**2):
        self.native = operator
        self.memory = memory

    def write(self, key: str, chunks: Iterable[bytes], *, overwrite: bool = False) -> ObjectInfo:
        size = 0
        with spool(chunks, memory=self.memory) as src:
            with translate("write", key):
                with self.native.open(key, "wb" if overwrite else "xb") as file:
                    for part in reader(src):
                        written = file.write(part)
                        if written != len(part):
                            raise OSError("Short remote write")
                        size += written
        return ObjectInfo(key, size)

    @contextmanager
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> Generator[Generator[bytes, None, None], None, None]:
        check_range(offset, length)
        with translate("open", key):
            with self.native.open(key, "rb") as file:
                if offset:
                    file.seek(offset)

                def data() -> Generator[bytes, None, None]:
                    remaining = length
                    while remaining is None or remaining > 0:
                        chunk = file.read(262144 if remaining is None else min(remaining, 262144))
                        if not chunk:
                            break
                        yield chunk
                        if remaining is not None:
                            remaining -= len(chunk)

                yield data()

    def list(self, prefix: str = "") -> Generator[ObjectInfo, None, None]:
        root = prefix.rpartition("/")[0]
        with translate("list", prefix):
            entries = self.native.list(root + "/" if root else "", recursive=True)
            for entry in entries:
                if entry.path.startswith(prefix) and entry.metadata.is_file:
                    yield info(entry.path, entry.metadata)

    def head(self, key: str) -> ObjectInfo:
        with translate("head", key):
            meta = self.native.stat(key)
        return info(key, meta)

    def delete(self, key: str) -> None:
        try:
            with translate("delete", key):
                self.native.delete(key)
        except NotFoundExc:
            return
