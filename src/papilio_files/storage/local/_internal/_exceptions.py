import errno
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from papilio_files.tools.exceptions import (
    AlreadyExistsExc,
    CapacityExc,
    NotFoundExc,
    PermissionExc,
    StorageExc,
)

errors = {
    errno.ENOENT: NotFoundExc,
    errno.EEXIST: AlreadyExistsExc,
    errno.EACCES: PermissionExc,
    errno.EPERM: PermissionExc,
    errno.EROFS: PermissionExc,
    errno.ENOSPC: CapacityExc,
}


@contextmanager
def translate(op: str, key: str | Path) -> Generator[None, None, None]:
    try:
        yield
    except OSError as exc:
        error = errors.get(exc.errno or 0, StorageExc)
        raise error(backend="local", operation=op, key=str(key), native_code=exc.errno) from exc
