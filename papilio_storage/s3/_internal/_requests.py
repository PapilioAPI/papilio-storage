from collections.abc import Generator, Iterable, Mapping
from itertools import islice
from typing import Any, NotRequired, TypedDict, cast

from papilio_storage._info import ObjectInfo
from papilio_storage._range import check_range


class Version(TypedDict, total=False):
    VersionId: str


class Read(Version, total=False):
    Range: str
    IfMatch: str


class Condition(TypedDict, total=False):
    IfNoneMatch: str


class Part(TypedDict):
    PartNumber: int
    ETag: str
    ChecksumCRC32: NotRequired[str]
    ChecksumCRC32C: NotRequired[str]
    ChecksumCRC64NVME: NotRequired[str]
    ChecksumSHA1: NotRequired[str]
    ChecksumSHA256: NotRequired[str]
    ChecksumSHA512: NotRequired[str]
    ChecksumMD5: NotRequired[str]
    ChecksumXXHASH64: NotRequired[str]
    ChecksumXXHASH3: NotRequired[str]
    ChecksumXXHASH128: NotRequired[str]


def read_options(version: str | None, offset: int, length: int | None) -> Read:
    check_range(offset, length)
    options: Read = {}
    if version is not None:
        options["VersionId"] = version
    if offset or length is not None:
        end = "" if length is None else str(offset + length - 1)
        options["Range"] = f"bytes={offset}-{end}"
    return options


def batches(keys: Iterable[str]) -> Generator[list[str], None, None]:
    items = iter(keys)
    while group := list(islice(items, 1000)):
        yield group


def info(item: Mapping[str, Any]) -> ObjectInfo:
    return ObjectInfo(
        item["Key"], item["Size"], item.get("LastModified"), item.get("ETag"), item.get("VersionId")
    )


def receipt(number: int, result: Mapping[str, Any]) -> Part:
    checksums = {
        k: v
        for k, v in result.items()
        if k.startswith("Checksum") and k not in ("ChecksumAlgorithm", "ChecksumType")
    }
    return cast(Part, {"PartNumber": number, "ETag": result["ETag"], **checksums})
