import os
import shutil
from collections.abc import AsyncGenerator, Iterable
from functools import partial
from itertools import islice
from pathlib import Path
from typing import TypeVar

import anyio
from anyio.to_thread import run_sync

from .. import LocalDir as Directory
from .. import LocalFile as File

T = TypeVar("T")


async def entries(items: Iterable[T]) -> AsyncGenerator[T, None]:
    source = iter(items)

    def page() -> list[T]:
        return list(islice(source, 256))

    while batch := await run_sync(page):
        for item in batch:
            yield item


class LocalDir:
    def __init__(self, root: str | Path):
        self._dir = Directory(root)
        self.root = self._dir.root

    async def create(
        self, *, parents: bool = True, exist_ok: bool = True, mode: int = 0o777
    ) -> None:
        await run_sync(partial(self._dir.create, parents=parents, exist_ok=exist_ok, mode=mode))

    async def delete(self, *, recursive: bool = False) -> None:
        await run_sync(partial(self._dir.delete, recursive=recursive))

    async def exists(self) -> bool:
        result = await run_sync(self._dir.exists)
        return result

    async def size(self) -> int:
        result = await run_sync(self._dir.size)
        return result

    async def disk_usage(self) -> shutil._ntuple_diskusage:
        result = await run_sync(self._dir.disk_usage)
        return result

    async def copy(self, target: str | Path, *, merge: bool = False) -> None:
        await run_sync(partial(self._dir.copy, target, merge=merge))

    async def move(self, target: str | Path) -> Path:
        result = await run_sync(self._dir.move, target)
        return result

    async def glob(
        self, pattern: str = "*", *, recursive: bool = False
    ) -> AsyncGenerator[Path, None]:
        async for path in entries(self._dir.glob(pattern, recursive=recursive)):
            yield path

    async def find(
        self,
        pattern: str = "*",
        *,
        min_size: int = 0,
        max_size: int | None = None,
        modified_since: float | None = None,
    ) -> AsyncGenerator[Path, None]:
        paths = self._dir.find(
            pattern, min_size=min_size, max_size=max_size, modified_since=modified_since
        )
        async for path in entries(paths):
            yield path

    async def differences(self, target: str | Path) -> AsyncGenerator[Path, None]:
        async for name in entries(self._dir.differences(target)):
            yield name

    async def sync(self, target: str | Path) -> int:
        count = await run_sync(self._dir.sync, target)
        return count


class LocalFile:
    def __init__(self, path: str | Path):
        self._file = File(path)
        self.path = self._file.path

    async def stat(self, *, follow_links: bool = True) -> os.stat_result:
        result = await run_sync(partial(self._file.stat, follow_links=follow_links))
        return result

    async def read(self, *, offset: int = 0, length: int | None = None) -> bytes:
        result = await run_sync(partial(self._file.read, offset=offset, length=length))
        return result

    async def write(
        self,
        data: bytes,
        *,
        atomic: bool = True,
        overwrite: bool = False,
        parents: bool = False,
        fsync: bool = False,
        buffering: int = -1,
    ) -> None:
        write = partial(
            self._file.write,
            data,
            atomic=atomic,
            overwrite=overwrite,
            parents=parents,
            fsync=fsync,
            buffering=buffering,
        )
        await run_sync(write)

    async def lines(self, encoding: str = "utf-8") -> AsyncGenerator[str, None]:
        async with await anyio.open_file(self.path, encoding=encoding) as file:
            async for line in file:
                yield line

    async def append(self, data: bytes) -> None:
        await run_sync(self._file.append, data)

    async def truncate(self, size: int = 0) -> None:
        await run_sync(self._file.truncate, size)

    async def delete(self, *, missing_ok: bool = True) -> None:
        await run_sync(partial(self._file.delete, missing_ok=missing_ok))

    async def copy(self, target: str | Path, *, overwrite: bool = False) -> None:
        await run_sync(partial(self._file.copy, target, overwrite=overwrite))

    async def move(self, target: str | Path) -> Path:
        result = await run_sync(self._file.move, target)
        return result

    async def chmod(self, mode: int) -> None:
        await run_sync(self._file.chmod, mode)

    async def link(self, target: str | Path, *, symbolic: bool = False) -> None:
        await run_sync(partial(self._file.link, target, symbolic=symbolic))

    async def rename(self, target: str | Path, *, replace: bool = False) -> Path:
        path = await run_sync(partial(self._file.rename, target, replace=replace))
        return path

    async def chown(self, *, user: str | int | None = None, group: str | int | None = None) -> None:
        await run_sync(partial(self._file.chown, user=user, group=group))

    async def touch(self, *, mode: int = 0o666, exist_ok: bool = True) -> None:
        await run_sync(partial(self._file.touch, mode=mode, exist_ok=exist_ok))

    async def read_text(self, encoding: str = "utf-8") -> str:
        text = await run_sync(self._file.read_text, encoding)
        return text

    async def write_text(
        self, text: str, *, encoding: str = "utf-8", overwrite: bool = False, parents: bool = False
    ) -> None:
        await run_sync(
            partial(
                self._file.write_text, text, encoding=encoding, overwrite=overwrite, parents=parents
            )
        )

    async def write_at(self, offset: int, data: bytes) -> int:
        count = await run_sync(self._file.write_at, offset, data)
        return count

    async def set_times(self, accessed: float, modified: float) -> None:
        await run_sync(self._file.set_times, accessed, modified)

    async def compare(self, other: str | Path) -> bool:
        same = await run_sync(self._file.compare, other)
        return same
