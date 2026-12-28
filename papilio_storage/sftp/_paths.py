from datetime import datetime, timezone
from posixpath import join

from .._info import ObjectInfo


def path(root: str, key: str) -> str:
    if any(part in {"", ".", ".."} for part in key.split("/")) or "\x00" in key:
        raise ValueError("Invalid relative SFTP key")
    return join(root, key)


def info(key: str, size: int | None, mtime: int | None) -> ObjectInfo:
    if size is None:
        raise ValueError("Server omitted file size")
    return ObjectInfo(
        key, size, datetime.fromtimestamp(mtime, timezone.utc) if mtime is not None else None
    )
