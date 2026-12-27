from collections.abc import AsyncGenerator
from pathlib import Path


async def watch(
    path: str | Path, *, recursive: bool = True, debounce: int = 250
) -> AsyncGenerator[set[tuple[str, Path]], None]:
    from watchfiles import awatch as changes

    async for batch in changes(path, recursive=recursive, debounce=debounce):
        yield {(event.name, Path(name)) for event, name in batch}
