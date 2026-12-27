from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ObjectInfo:
    key: str
    size: int
    modified: datetime | None = None
    etag: str | None = None
    version: str | None = None
    content_type: str | None = None


def check_range(offset: int, length: int | None) -> None:
    if offset < 0 or (length is not None and length <= 0):
        raise ValueError("Expected non-negative offset and positive length")
