"""Bounded reads for storage backends that expose a file-like reader."""

from collections.abc import AsyncGenerator, Awaitable, Callable, Generator

CHUNK_SIZE = 256 * 1024


def check_range(offset: int, length: int | None) -> None:
    if offset < 0 or (length is not None and length <= 0):
        raise ValueError("Expected non-negative offset and positive length")


def chunks(read: Callable[[int], bytes], length: int | None) -> Generator[bytes, None, None]:
    if length is None:
        while chunk := read(CHUNK_SIZE):
            yield chunk
        return
    while length > 0:
        chunk = read(min(length, CHUNK_SIZE))
        if not chunk:
            return
        yield chunk
        length -= len(chunk)


async def async_chunks(
    read: Callable[[int], Awaitable[bytes]], length: int | None
) -> AsyncGenerator[bytes, None]:
    if length is None:
        while chunk := await read(CHUNK_SIZE):
            yield chunk
        return
    while length > 0:
        chunk = await read(min(length, CHUNK_SIZE))
        if not chunk:
            return
        yield chunk
        length -= len(chunk)
