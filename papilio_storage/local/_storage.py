import os
import stat
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

from papilio_files.tools.exceptions import NotFoundExc

from .._base import Storage
from .._info import ObjectInfo
from .._range import CHUNK_SIZE, check_range
from ._directories import LocalDir
from ._internal._exceptions import translate
from ._internal._paths import info, reader, target, writer


def scan(root: Path, prefix: str) -> Generator[ObjectInfo, None, None]:
    if prefix.startswith("/"):
        raise ValueError("Expected relative prefix")
    parent = prefix.rpartition("/")[0]
    try:
        with target(root, parent + "/entry" if parent else "entry", "list") as (base, _):
            yield from walk(base, parent, prefix)
    except NotFoundExc:
        if not parent or not root.is_dir():
            raise


def walk(base: int, parent: str, prefix: str) -> Generator[ObjectInfo, None, None]:
    def failed(exc: OSError) -> None:
        raise exc

    for directory, dirs, names, fd in os.fwalk(".", dir_fd=base, onerror=failed):
        dirs[:] = [d for d in dirs if not d.startswith(".papilio-tmp-") and "\\" not in d]
        for name in names:
            if name.startswith(".papilio-tmp-") or "\\" in name:
                continue
            key = (Path(parent) / directory / name).as_posix()
            if key.startswith(prefix):
                try:
                    result = os.stat(name, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(result.st_mode):
                    yield info(key, result)


class LocalStorage(Storage):
    def __init__(self, root: str | Path):
        self.directory = LocalDir(root)

    def _same_location(self, other: Storage) -> bool:
        return isinstance(other, LocalStorage) and self.directory.root == other.directory.root

    def write(
        self, key: str, chunks: Iterable[bytes], *, overwrite: bool = False, parents: bool = False
    ) -> ObjectInfo:
        size = 0
        with writer(self.directory.root, key, overwrite, parents) as file:
            for part in chunks:
                with translate("write", key):
                    size += file.write(part)
        return ObjectInfo(key, size)

    @contextmanager
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> Generator[Generator[bytes, None, None], None, None]:
        check_range(offset, length)
        with reader(self.directory.root, key, offset) as file:

            def data() -> Generator[bytes, None, None]:
                remaining = length
                while remaining is None or remaining > 0:
                    with translate("read", key):
                        size = CHUNK_SIZE if remaining is None else min(remaining, CHUNK_SIZE)
                        part = file.read(size)
                    if not part:
                        return
                    yield part
                    if remaining is not None:
                        remaining -= len(part)

            yield data()

    def head(self, key: str) -> ObjectInfo:
        with target(self.directory.root, key, "head") as (fd, name), translate("head", key):
            return info(key, os.stat(name, dir_fd=fd, follow_symlinks=False))

    def list(self, prefix: str = "") -> Generator[ObjectInfo, None, None]:
        with translate("list", prefix):
            yield from scan(self.directory.root, prefix)

    def delete(self, key: str) -> None:
        try:
            with target(self.directory.root, key, "delete") as (fd, name), translate("delete", key):
                os.unlink(name, dir_fd=fd)
        except NotFoundExc:
            if not self.directory.exists():
                raise
