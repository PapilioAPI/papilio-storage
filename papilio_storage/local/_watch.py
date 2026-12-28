from collections.abc import Generator
from pathlib import Path


def watch(
    path: str | Path, *, recursive: bool = True, debounce: int = 250
) -> Generator[set[tuple[str, Path]], None, None]:
    from watchfiles import watch as changes

    for batch in changes(path, recursive=recursive, debounce=debounce):
        yield {(event.name, Path(name)) for event, name in batch}
