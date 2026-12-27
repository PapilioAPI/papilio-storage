from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Generator, Iterable, Mapping
from contextlib import AbstractContextManager

from papilio_files.storage._info import ObjectInfo
from papilio_files.tools.exceptions import NotFoundExc, StorageExc


class Storage(ABC):
    @abstractmethod
    def write(
        self, key: str, chunks: Iterable[bytes], *, overwrite: bool = False
    ) -> ObjectInfo: ...
    @abstractmethod
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AbstractContextManager[Generator[bytes, None, None]]: ...
    @abstractmethod
    def head(self, key: str) -> ObjectInfo: ...
    @abstractmethod
    def list(self, prefix: str = "") -> Generator[ObjectInfo, None, None]: ...
    @abstractmethod
    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool:
        try:
            self.head(key)
        except NotFoundExc:
            return False
        return True

    def copy(
        self, source: str, target: str, *, to: Storage | None = None, overwrite: bool = False
    ) -> ObjectInfo:
        destination = self if to is None else to
        with self.open(source) as stream:
            info = destination.write(target, stream, overwrite=overwrite)
        return info

    def delete_many(self, keys: Iterable[str]) -> dict[str, Exception]:
        failures: dict[str, Exception] = {}
        for key in keys:
            try:
                self.delete(key)
            except (StorageExc, ValueError) as exc:
                failures[key] = exc
        return failures

    def _same_location(self, other: Storage) -> bool:
        return self is other

    def move(
        self, source: str, target: str, *, to: Storage | None = None, overwrite: bool = False
    ) -> ObjectInfo:
        if source == target and (to is None or self._same_location(to)):
            raise ValueError("Source and destination are identical")
        info = self.copy(source, target, to=to, overwrite=overwrite)
        self.delete(source)
        return info

    def head_many(self, keys: Iterable[str]) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = self.head(key)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    def exists_many(self, keys: Iterable[str]) -> dict[str, bool | Exception]:
        result: dict[str, bool | Exception] = {}
        for key in keys:
            try:
                result[key] = self.exists(key)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    def copy_many(
        self, keys: Mapping[str, str], *, to: Storage | None = None, overwrite: bool = False
    ) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = self.copy(key, keys[key], to=to, overwrite=overwrite)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    def move_many(
        self, keys: Mapping[str, str], *, to: Storage | None = None, overwrite: bool = False
    ) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = self.move(key, keys[key], to=to, overwrite=overwrite)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result
