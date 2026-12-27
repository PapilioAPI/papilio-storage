import os
from collections.abc import Iterable
from hashlib import file_digest
from pathlib import Path

from ._internal._exceptions import translate


def sparse(path: str | Path, size: int) -> None:
    if size < 0:
        raise ValueError("Negative file size")
    with translate("sparse", path), Path(path).open("xb") as file:
        file.truncate(size)


def allocated(path: str | Path) -> int:
    with translate("allocated", path):
        return os.stat(path).st_blocks * 512


def duplicates(paths: Iterable[str | Path]) -> list[list[Path]]:
    """Only hash equal-sized candidates, without keeping file contents."""
    by_size: dict[int, list[Path]] = {}
    for path in paths:
        with translate("stat", path):
            by_size.setdefault(os.stat(path).st_size, []).append(Path(path))
    result = []
    for group in by_size.values():
        if len(group) < 2:
            continue
        by_hash: dict[bytes, list[Path]] = {}
        for candidate in group:
            with translate("hash", candidate), candidate.open("rb") as file:
                digest = file_digest(file, "sha256").digest()
                by_hash.setdefault(digest, []).append(candidate)
        result.extend(matches for matches in by_hash.values() if len(matches) > 1)
    return result
