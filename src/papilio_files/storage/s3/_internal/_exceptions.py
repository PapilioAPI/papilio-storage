from collections.abc import Generator
from contextlib import contextmanager

from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)

from papilio_files.tools.exceptions import (
    AlreadyExistsExc,
    ConnectionExc,
    MultipartExc,
    NotFoundExc,
    ObjectChangedExc,
    PermissionExc,
    StorageExc,
    TimeoutExc,
)

errors = {
    "404": NotFoundExc,
    "NoSuchKey": NotFoundExc,
    "NoSuchBucket": NotFoundExc,
    "NoSuchVersion": NotFoundExc,
    "NotFound": NotFoundExc,
    "412": AlreadyExistsExc,
    "PreconditionFailed": AlreadyExistsExc,
    "403": PermissionExc,
    "AccessDenied": PermissionExc,
    "InvalidPart": MultipartExc,
    "NoSuchUpload": MultipartExc,
    "EntityTooSmall": MultipartExc,
    "RequestTimeout": TimeoutExc,
}


@contextmanager
def translate(
    op: str, bucket: str, key: str | None = None, number: int | None = None
) -> Generator[None, None, None]:
    try:
        yield
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        error = errors.get(code, StorageExc)
        if error is AlreadyExistsExc and op in {"open", "copy_part", "copy"}:
            error = ObjectChangedExc
        request_id = exc.response.get("ResponseMetadata", {}).get("RequestId")
        raise error(
            backend="s3",
            operation=op,
            key=key,
            bucket=bucket,
            native_code=code,
            request_id=request_id,
            part_number=number,
        ) from exc
    except (ConnectTimeoutError, ReadTimeoutError) as exc:
        raise TimeoutExc(backend="s3", operation=op, key=key, bucket=bucket) from exc
    except EndpointConnectionError as exc:
        raise ConnectionExc(backend="s3", operation=op, key=key, bucket=bucket) from exc
    except BotoCoreError as exc:
        raise StorageExc(backend="s3", operation=op, key=key, bucket=bucket) from exc
