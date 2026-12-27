from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator, AsyncIterable, Iterable, Mapping
from contextlib import AbstractAsyncContextManager

from papilio_files.storage._info import ObjectInfo
from papilio_files.tools.exceptions import NotFoundExc, StorageExc


class Storage(ABC):
    @abstractmethod
    async def write(
        self, key: str, chunks: AsyncIterable[bytes], *, overwrite: bool = False
    ) -> ObjectInfo: ...
    @abstractmethod
    def open(
        self, key: str, *, offset: int = 0, length: int | None = None
    ) -> AbstractAsyncContextManager[AsyncGenerator[bytes, None]]: ...
    @abstractmethod
    async def head(self, key: str) -> ObjectInfo: ...
    @abstractmethod
    def list(self, prefix: str = "") -> AsyncGenerator[ObjectInfo, None]: ...
    @abstractmethod
    async def delete(self, key: str) -> None: ...

    async def exists(self, key: str) -> bool:
        try:
            await self.head(key)
        except NotFoundExc:
            return False
        return True

    async def copy(
        self, source: str, target: str, *, to: Storage | None = None, overwrite: bool = False
    ) -> ObjectInfo:
        destination = self if to is None else to
        async with self.open(source) as stream:
            info = await destination.write(target, stream, overwrite=overwrite)
        return info

    async def delete_many(self, keys: Iterable[str]) -> dict[str, Exception]:
        failures: dict[str, Exception] = {}
        for key in keys:
            try:
                await self.delete(key)
            except (StorageExc, ValueError) as exc:
                failures[key] = exc
        return failures

    def _same_location(self, other: Storage) -> bool:
        return self is other

    async def move(
        self, source: str, target: str, *, to: Storage | None = None, overwrite: bool = False
    ) -> ObjectInfo:
        if source == target and (to is None or self._same_location(to)):
            raise ValueError("Source and destination are identical")
        info = await self.copy(source, target, to=to, overwrite=overwrite)
        await self.delete(source)
        return info

    async def head_many(self, keys: Iterable[str]) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = await self.head(key)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    async def exists_many(self, keys: Iterable[str]) -> dict[str, bool | Exception]:
        result: dict[str, bool | Exception] = {}
        for key in keys:
            try:
                result[key] = await self.exists(key)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    async def copy_many(
        self, keys: Mapping[str, str], *, to: Storage | None = None, overwrite: bool = False
    ) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = await self.copy(key, keys[key], to=to, overwrite=overwrite)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result

    async def move_many(
        self, keys: Mapping[str, str], *, to: Storage | None = None, overwrite: bool = False
    ) -> dict[str, ObjectInfo | Exception]:
        result: dict[str, ObjectInfo | Exception] = {}
        for key in keys:
            try:
                result[key] = await self.move(key, keys[key], to=to, overwrite=overwrite)
            except (StorageExc, ValueError) as exc:
                result[key] = exc
        return result
