from collections.abc import AsyncGenerator, AsyncIterable, Generator
from contextlib import asynccontextmanager, contextmanager, suppress
from posixpath import join
from stat import S_ISDIR, S_ISREG
from uuid import uuid4

from asyncssh import (
    SFTPClient,
    SFTPError,
    SFTPFileAlreadyExists,
    SFTPNoSuchFile,
    SFTPPermissionDenied,
)

from papilio_files.storage._info import ObjectInfo, check_range
from papilio_files.storage.aio import Storage
from papilio_files.storage.sftp._paths import info, path
from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc, PermissionExc, StorageExc


@contextmanager
def translate(op: str, key: str) -> Generator[None, None, None]:
    try:
        yield
    except (OSError, SFTPError) as exc:
        error = StorageExc
        if isinstance(exc, (FileNotFoundError, SFTPNoSuchFile)):
            error = NotFoundExc
        elif isinstance(exc, (PermissionError, SFTPPermissionDenied)):
            error = PermissionExc
        elif isinstance(exc, (FileExistsError, SFTPFileAlreadyExists)):
            error = AlreadyExistsExc
        raise error(backend="sftp", operation=op, key=key) from exc


class SFTPStorage(Storage):
    """Borrow an authenticated SFTP connection. Use a server-confined root."""

    def __init__(self, client: SFTPClient, root: str):
        self.native = client
        self.root = root

    async def head(self, key: str) -> ObjectInfo:
        with translate("head", key):
            item = await self.native.lstat(path(self.root, key))
            if not S_ISREG(item.permissions or 0):
                raise ValueError("Expected regular file")
            return info(key, item.size, item.mtime)

    async def write(
        self, key: str, chunks: AsyncIterable[bytes], *, overwrite: bool = False
    ) -> ObjectInfo:
        dest = path(self.root, key)
        temp = dest + ".tmp-" + uuid4().hex
        size = 0
        with translate("write", key):
            try:
                async with self.native.open(temp, "xb") as file:
                    async for part in chunks:
                        await file.write(part)
                        size += len(part)
                if overwrite:
                    await self.native.posix_rename(temp, dest)
                else:
                    await self.native.rename(temp, dest)
            except BaseException:
                with suppress(OSError, SFTPError):
                    await self.native.remove(temp)
                raise
        return ObjectInfo(key, size)

    @asynccontextmanager
    async def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AsyncGenerator[AsyncGenerator[bytes, None], None]:
        check_range(offset, length)
        with translate("open", key):
            async with self.native.open(path(self.root, key), "rb") as file:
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

    async def delete(self, key: str) -> None:
        with suppress(NotFoundExc), translate("delete", key):
            await self.native.remove(path(self.root, key))

    async def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]:
        stack = [""]
        with translate("list", prefix):
            while stack:
                base = stack.pop()
                async for item in self.native.scandir(join(self.root, base)):
                    if item.filename in (".", ".."):
                        continue
                    key = join(base, item.filename)
                    mode = item.attrs.permissions or 0
                    if S_ISDIR(mode):
                        stack.append(key)
                    elif S_ISREG(mode) and key.startswith(prefix):
                        yield info(key, item.attrs.size, item.attrs.mtime)
