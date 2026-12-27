from __future__ import annotations

from collections.abc import Generator, Iterable
from contextlib import contextmanager, suppress
from posixpath import join
from stat import S_ISDIR, S_ISREG
from typing import TYPE_CHECKING
from uuid import uuid4

from papilio_files.storage import Storage
from papilio_files.storage._info import ObjectInfo, check_range
from papilio_files.storage.sftp._paths import info, path
from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc, PermissionExc, StorageExc

if TYPE_CHECKING:
    from paramiko import SFTPClient


@contextmanager
def translate(op: str, key: str) -> Generator[None, None, None]:
    try:
        yield
    except OSError as exc:
        error = StorageExc
        if isinstance(exc, (FileNotFoundError,)):
            error = NotFoundExc
        elif isinstance(exc, (PermissionError,)):
            error = PermissionExc
        elif isinstance(exc, (FileExistsError,)):
            error = AlreadyExistsExc
        raise error(backend="sftp", operation=op, key=key) from exc


class SFTPStorage(Storage):
    """Borrow an authenticated SFTP connection. Use a server-confined root."""

    def __init__(self, client: SFTPClient, root: str):
        self.native = client
        self.root = root

    def head(self, key: str) -> ObjectInfo:
        with translate("head", key):
            item = self.native.lstat(path(self.root, key))
            if not S_ISREG(item.st_mode or 0):
                raise ValueError("Expected regular file")
            return info(key, item.st_size, item.st_mtime)

    def write(self, key: str, chunks: Iterable[bytes], *, overwrite: bool = False) -> ObjectInfo:
        dest = path(self.root, key)
        temp = dest + ".tmp-" + uuid4().hex
        size = 0
        with translate("write", key):
            try:
                with self.native.open(temp, "wxb") as file:
                    for part in chunks:
                        file.write(part)
                        size += len(part)
                if overwrite:
                    self.native.posix_rename(temp, dest)
                else:
                    self.native.rename(temp, dest)
            except BaseException:
                with suppress(OSError):
                    self.native.remove(temp)
                raise
        return ObjectInfo(key, size)

    @contextmanager
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> Generator[Generator[bytes, None, None], None, None]:
        check_range(offset, length)
        with translate("open", key):
            with self.native.open(path(self.root, key), "rb") as file:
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

    def delete(self, key: str) -> None:
        with suppress(NotFoundExc), translate("delete", key):
            self.native.remove(path(self.root, key))

    def list(self, prefix: str = "") -> Generator[ObjectInfo, None, None]:
        stack = [""]
        with translate("list", prefix):
            while stack:
                base = stack.pop()
                for item in self.native.listdir_iter(join(self.root, base)):
                    if item.filename in (".", ".."):
                        continue
                    key = join(base, item.filename)
                    mode = item.st_mode or 0
                    if S_ISDIR(mode):
                        stack.append(key)
                    elif S_ISREG(mode) and key.startswith(prefix):
                        yield info(key, item.st_size, item.st_mtime)
