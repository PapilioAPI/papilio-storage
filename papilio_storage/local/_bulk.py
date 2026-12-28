from collections.abc import Iterable, Mapping
from os import stat_result
from pathlib import Path

from papilio_files.tools.exceptions import StorageExc

from ._files import LocalFile


def stat_many(paths: Iterable[Path]) -> dict[Path, stat_result | StorageExc]:
    results: dict[Path, stat_result | StorageExc] = {}
    for path in paths:
        try:
            results[path] = LocalFile(path).stat()
        except StorageExc as exc:
            results[path] = exc
    return results


def copy_many(paths: Mapping[Path, Path], *, overwrite: bool = False) -> dict[Path, StorageExc]:
    errors = {}
    for source, dest in paths.items():
        try:
            LocalFile(source).copy(dest, overwrite=overwrite)
        except StorageExc as exc:
            errors[source] = exc
    return errors


def move_many(paths: Mapping[Path, Path]) -> dict[Path, StorageExc]:
    errors = {}
    for source, dest in paths.items():
        try:
            LocalFile(source).move(dest)
        except StorageExc as exc:
            errors[source] = exc
    return errors


def delete_many(paths: Iterable[Path]) -> dict[Path, StorageExc]:
    errors = {}
    for path in paths:
        try:
            LocalFile(path).delete()
        except StorageExc as exc:
            errors[path] = exc
    return errors
