from asyncio import run
from io import BytesIO

import pytest

from papilio_storage._range import async_chunks, chunks


@pytest.mark.parametrize("length, expected", [(3, b"abc"), (10, b"abcde"), (None, b"abcde")])
def test_short_reads_count_bytes_and_stop_at_eof(length: int | None, expected: bytes) -> None:
    stream = BytesIO(b"abcde")

    def read(size: int) -> bytes:
        return stream.read(min(size, 2))

    async def async_read(size: int) -> bytes:
        return read(size)

    async def collect() -> bytes:
        return b"".join([chunk async for chunk in async_chunks(async_read, length)])

    assert b"".join(chunks(read, length)) == expected
    assert stream.tell() == len(expected)
    stream.seek(0)
    assert run(collect()) == expected
    assert stream.tell() == len(expected)
