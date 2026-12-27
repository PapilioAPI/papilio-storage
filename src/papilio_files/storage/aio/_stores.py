from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from types import TracebackType
from typing import Self, TypeVar

from ._base import Storage

S = TypeVar("S", bound=Storage)


class Storages:
    """Optional named collection. Only connections opened via enter are owned."""

    def __init__(self, stores: Mapping[str, Storage] | None = None):
        self._stores = dict(stores or {})
        self._opening: set[str] = set()
        self._stack: AsyncExitStack | None = None

    def get(self, name: str) -> Storage:
        return self._stores[name]

    async def __aenter__(self) -> Self:
        if self._stack is not None:
            raise RuntimeError("Collection already open")
        self._stack = AsyncExitStack()
        return self

    async def enter(self, name: str, connection: AbstractAsyncContextManager[S]) -> S:
        if self._stack is None:
            raise RuntimeError("Open the collection first")
        if name in self._stores or name in self._opening:
            raise KeyError(name)
        self._opening.add(name)
        try:
            store = await self._stack.enter_async_context(connection)
            self._stores[name] = store
            self._stack.callback(self._stores.pop, name)
            return store
        finally:
            self._opening.remove(name)

    async def __aexit__(
        self, kind: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        stack, self._stack = self._stack, None
        if stack is not None:
            await stack.__aexit__(kind, exc, tb)
