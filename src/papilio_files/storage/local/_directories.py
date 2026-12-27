import os
import shutil
from collections.abc import Generator
from pathlib import Path

from ._internal._exceptions import translate


class LocalDir:
    def __init__(self, root: str | Path):
        self.root = Path(root).absolute()

    def exists(self) -> bool:
        return self.root.is_dir()

    def create(self, *, parents: bool = True, exist_ok: bool = True, mode: int = 0o777) -> None:
        with translate("mkdir", self.root):
            self.root.mkdir(mode, parents, exist_ok)

    def delete(self, *, recursive: bool = False) -> None:
        with translate("rmdir", self.root):
            if recursive:
                shutil.rmtree(self.root)
            else:
                self.root.rmdir()

    def glob(self, pattern: str = "*", *, recursive: bool = False) -> Generator[Path, None, None]:
        search = self.root.rglob if recursive else self.root.glob
        with translate("glob", self.root):
            yield from search(pattern)

    def copy(self, target: str | Path, *, merge: bool = False) -> None:
        with translate("copytree", self.root):
            shutil.copytree(self.root, target, symlinks=True, dirs_exist_ok=merge)

    def move(self, target: str | Path) -> Path:
        with translate("move", self.root):
            return Path(shutil.move(str(self.root), str(target)))

    def size(self) -> int:
        def fail(exc: OSError) -> None:
            raise exc

        total = 0
        with translate("size", self.root):
            for folder, _, names in os.walk(self.root, onerror=fail):
                for name in names:
                    path = Path(folder, name)
                    if not path.is_symlink() and path.is_file():
                        total += path.stat().st_size
        return total

    def available(self, *, quota: int | None = None) -> int:
        """Point-in-time capacity, optionally limited by logical directory size."""
        if quota is not None and quota < 0:
            raise ValueError("Negative quota")
        free = self.disk_usage().free
        if quota is None:
            return free
        return min(free, max(0, quota - self.size()))

    def disk_usage(self) -> shutil._ntuple_diskusage:
        with translate("disk_usage", self.root):
            return shutil.disk_usage(self.root)

    def find(
        self,
        pattern: str = "*",
        *,
        min_size: int = 0,
        max_size: int | None = None,
        modified_since: float | None = None,
    ) -> Generator[Path, None, None]:
        with translate("find", self.root):
            for path in self.glob(pattern, recursive=True):
                if path.is_symlink() or not path.is_file():
                    continue
                stat = path.stat()
                if stat.st_size < min_size or (max_size is not None and stat.st_size > max_size):
                    continue
                if modified_since is None or stat.st_mtime >= modified_since:
                    yield path

    def differences(self, target: str | Path) -> Generator[Path, None, None]:
        """Yield missing or changed regular files relative to this directory."""
        from ._files import LocalFile

        other = Path(target).resolve()
        root = self.root.resolve()
        if root == other or root in other.parents or other in root.parents:
            raise ValueError("Directories must be disjoint")
        for path in self.find():
            name = path.relative_to(self.root)
            dest = other / name
            if not dest.resolve().is_relative_to(other):
                raise ValueError("Destination leaves target directory")
            if not dest.is_file() or not LocalFile(path).compare(dest):
                yield name

    def sync(self, target: str | Path) -> int:
        """Copy changed files into a trusted tree. Keep destination-only files."""
        from ._files import LocalFile

        count = 0
        with translate("sync", self.root):
            for name in self.differences(target):
                dest = Path(target) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                LocalFile(self.root / name).copy(dest, overwrite=True)
                count += 1
        return count
