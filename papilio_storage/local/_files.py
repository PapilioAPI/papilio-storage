from __future__ import annotations

import filecmp
import mmap
import os
import shutil
from collections.abc import Generator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import TYPE_CHECKING

from papilio_files.paths import output

from ._internal._exceptions import translate

if TYPE_CHECKING:
    import portalocker


class LocalFile:
    """Trusted paths, with normal operating system link semantics."""

    def __init__(self, path: str | Path):
        self.path = Path(path).absolute()

    def stat(self, *, follow_links: bool = True) -> os.stat_result:
        with translate("stat", self.path):
            return self.path.stat(follow_symlinks=follow_links)

    def read(self, *, offset: int = 0, length: int | None = None) -> bytes:
        if offset < 0 or (length is not None and length < 0):
            raise ValueError("Negative range")
        with translate("read", self.path), self.path.open("rb") as file:
            file.seek(offset)
            return file.read(-1 if length is None else length)

    def lines(self, encoding: str = "utf-8") -> Generator[str, None, None]:
        with translate("read", self.path), self.path.open(encoding=encoding) as file:
            yield from file

    def write(
        self,
        data: bytes,
        *,
        atomic: bool = True,
        overwrite: bool = False,
        parents: bool = False,
        fsync: bool = False,
        buffering: int = -1,
    ) -> None:
        with translate("write", self.path):
            if parents:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            dest = output(self.path, overwrite) if atomic else nullcontext(self.path)
            with (
                dest as path,
                path.open("wb" if atomic or overwrite else "xb", buffering=buffering) as file,
            ):
                view = memoryview(data)
                while view:
                    written = file.write(view)
                    if not written:
                        raise OSError("Incomplete write")
                    view = view[written:]
                if fsync:
                    file.flush()
                    os.fsync(file.fileno())

    def append(self, data: bytes) -> None:
        with translate("append", self.path), self.path.open("ab") as file:
            file.write(data)

    def truncate(self, size: int = 0) -> None:
        with translate("truncate", self.path):
            os.truncate(self.path, size)

    def copy(self, target: str | Path, *, overwrite: bool = False) -> None:
        with translate("copy", self.path), output(target, overwrite) as path:
            shutil.copy2(self.path, path)

    def move(self, target: str | Path) -> Path:
        with translate("move", self.path):
            return Path(shutil.move(str(self.path), str(target)))

    def delete(self, *, missing_ok: bool = True) -> None:
        with translate("delete", self.path):
            self.path.unlink(missing_ok)

    def chmod(self, mode: int) -> None:
        with translate("chmod", self.path):
            self.path.chmod(mode)

    def link(self, target: str | Path, *, symbolic: bool = False) -> None:
        with translate("link", self.path):
            link = os.symlink if symbolic else os.link
            link(self.path, target)

    def compare(self, other: str | Path) -> bool:
        with translate("compare", self.path):
            return filecmp.cmp(self.path, other, shallow=False)

    @contextmanager
    def mapped(self, *, writable: bool = False) -> Generator[mmap.mmap, None, None]:
        access = mmap.ACCESS_WRITE if writable else mmap.ACCESS_READ
        with self.path.open("r+b" if writable else "rb") as file:
            with mmap.mmap(file.fileno(), 0, access=access) as view:
                yield view

    def lock(self, *, shared: bool = False, timeout: float = 5) -> portalocker.Lock:
        import portalocker

        mode = portalocker.LOCK_SH if shared else portalocker.LOCK_EX
        return portalocker.Lock(
            self.path,
            mode="rb" if shared else "a+b",
            timeout=timeout,
            flags=mode | portalocker.LOCK_NB,
        )

    def rename(self, target: str | Path, *, replace: bool = False) -> Path:
        with translate("rename", self.path):
            if replace:
                return self.path.replace(target)
            return self.path.rename(target)

    def chown(self, *, user: str | int | None = None, group: str | int | None = None) -> None:
        with translate("chown", self.path):
            if user is not None:
                shutil.chown(self.path, user, group)
            elif group is not None:
                shutil.chown(self.path, group=group)
            else:
                raise ValueError("Provide user or group")

    def touch(self, *, mode: int = 0o666, exist_ok: bool = True) -> None:
        with translate("touch", self.path):
            self.path.touch(mode, exist_ok)

    def read_text(self, encoding: str = "utf-8") -> str:
        with translate("read_text", self.path):
            return self.path.read_text(encoding=encoding)

    def write_text(
        self, text: str, *, encoding: str = "utf-8", overwrite: bool = False, parents: bool = False
    ) -> None:
        self.write(text.encode(encoding), overwrite=overwrite, parents=parents)

    def write_at(self, offset: int, data: bytes) -> int:
        if offset < 0:
            raise ValueError("Negative offset")
        with translate("write_at", self.path), self.path.open("r+b") as file:
            file.seek(offset)
            return file.write(data)

    def set_times(self, accessed: float, modified: float) -> None:
        with translate("set_times", self.path):
            os.utime(self.path, (accessed, modified))
