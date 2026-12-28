"""Measure end-to-end LocalStorage writes with hashing and MIME detection."""

import argparse
import asyncio
import resource
import tempfile
from collections.abc import AsyncGenerator
from time import perf_counter

from papilio_storage.local.aio import LocalStorage
from papilio_files.streams.aio import FileStream


async def run(mib: int) -> None:
    async def source() -> AsyncGenerator[bytes, None]:
        chunk = bytes(256 * 1024)
        for _ in range(mib * 4):
            yield chunk

    with tempfile.TemporaryDirectory() as root:
        store = LocalStorage(root)
        stream = FileStream(source())
        started = perf_counter()
        info = await store.write("sample", stream)
        elapsed = perf_counter() - started
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        assert info.size == stream.size == mib * 1024**2
        print(f"{mib} MiB in {elapsed:.3f}s, {mib / elapsed:.1f} MiB/s, max RSS {peak} KiB (Linux)")
        print(stream.mime_type, stream.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mib", type=int, default=64)
    args = parser.parse_args()
    asyncio.run(run(args.mib))
