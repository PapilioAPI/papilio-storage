import os
import stat
from collections.abc import Generator
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from papilio_files.storage._info import ObjectInfo

from ._exceptions import translate


def info(key: str, result: os.stat_result) -> ObjectInfo:
    if not stat.S_ISREG(result.st_mode):
        raise ValueError("Expected a regular file")
    return ObjectInfo(key, result.st_size, datetime.fromtimestamp(result.st_mtime, timezone.utc))


@contextmanager
def target(
    root: Path, key: str, op: str, parents: bool = False
) -> Generator[tuple[int, str], None, None]:
    parts = key.split("/")
    if (
        "\\" in key
        or "\0" in key
        or any(p in {"", ".", ".."} or p.startswith(".papilio-tmp-") for p in parts)
    ):
        raise ValueError("Expected a relative object key")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with translate(op, key):
        fd = os.open(root, flags)
    try:
        with translate(op, key):
            for part in parts[:-1]:
                if parents:
                    with suppress(FileExistsError):
                        os.mkdir(part, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
        yield fd, parts[-1]
    finally:
        os.close(fd)


@contextmanager
def writer(root: Path, key: str, overwrite: bool, parents: bool) -> Generator[BinaryIO, None, None]:
    with target(root, key, "write", parents) as (fd, name):
        temp = f".papilio-tmp-{uuid4().hex}"
        with translate("write", key):
            handle = os.open(temp, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600, dir_fd=fd)
        try:
            with os.fdopen(handle, "wb") as file:
                yield file
                with translate("write", key):
                    file.flush()
            publish = os.replace if overwrite else os.link
            with translate("write", key):
                publish(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
        finally:
            with suppress(FileNotFoundError):
                os.unlink(temp, dir_fd=fd)


@contextmanager
def reader(root: Path, key: str, offset: int) -> Generator[BinaryIO, None, None]:
    with target(root, key, "open") as (fd, name):
        with translate("open", key):
            handle = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
            try:
                entry = info(key, os.fstat(handle))
                if offset and offset >= entry.size:
                    raise ValueError("Offset outside object")
                file = os.fdopen(handle, "rb")
            except BaseException:
                os.close(handle)
                raise
        with file:
            if offset:
                file.seek(offset)
            yield file
