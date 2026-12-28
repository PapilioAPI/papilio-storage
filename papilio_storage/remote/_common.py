from collections.abc import Generator
from contextlib import contextmanager

import opendal
from papilio_files.tools.exceptions import AlreadyExistsExc, NotFoundExc, PermissionExc, StorageExc

from .._info import ObjectInfo


def info(key: str, meta: opendal.types.Metadata) -> ObjectInfo:
    if not meta.is_file:
        raise ValueError("Expected a file")
    return ObjectInfo(
        key, meta.content_length, meta.last_modified, meta.etag, meta.version, meta.content_type
    )


@contextmanager
def translate(operation: str, key: str) -> Generator[None, None, None]:
    try:
        yield
    except (
        opendal.exceptions.Error,
        opendal.exceptions.Unexpected,
        opendal.exceptions.Unsupported,
        opendal.exceptions.PermissionDenied,
        opendal.exceptions.ConditionNotMatch,
        opendal.exceptions.NotFound,
        opendal.exceptions.AlreadyExists,
        opendal.exceptions.IsADirectory,
        opendal.exceptions.NotADirectory,
        opendal.exceptions.Conflict,
        opendal.exceptions.RateLimited,
        opendal.exceptions.RangeNotSatisfied,
        opendal.exceptions.ChecksumMismatch,
        opendal.exceptions.IsSameFile,
    ) as exc:
        error = {
            opendal.exceptions.NotFound: NotFoundExc,
            opendal.exceptions.PermissionDenied: PermissionExc,
            opendal.exceptions.ConditionNotMatch: AlreadyExistsExc,
            opendal.exceptions.AlreadyExists: AlreadyExistsExc,
        }.get(type(exc), StorageExc)
        raise error(
            backend="opendal", operation=operation, key=key, native_code=type(exc).__name__
        ) from exc
