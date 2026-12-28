from collections.abc import AsyncGenerator

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def source():
    async def stream(*parts: bytes) -> AsyncGenerator[bytes, None]:
        for part in parts:
            yield part

    return stream
