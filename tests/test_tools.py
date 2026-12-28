import hashlib
import os

import pytest
from papilio_files.streams.aio import FileStream, blocks, read
from papilio_files.tools.exceptions import EncryptionExc

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("size", [0, 1, 262144, 524315])
async def test_encrypted_stream(size, tmp_path, source):
    pytest.importorskip("nacl")
    from papilio_files.crypto.aio import StreamCipher

    from papilio_storage.local.aio import LocalStorage

    cipher = StreamCipher(os.urandom(32))
    data = os.urandom(size)
    store = LocalStorage(tmp_path)
    plain = FileStream(source(data))
    await store.write("encrypted", cipher.encrypt(plain, aad=b"payload"))
    assert plain.hexdigest() == hashlib.sha256(data).hexdigest()
    encrypted = blocks(read(tmp_path / "encrypted"), 127)
    stream = cipher.decrypt(encrypted, aad=b"payload")
    assert b"".join([part async for part in stream]) == data
    with pytest.raises(EncryptionExc):
        await store.write("invalid", cipher.decrypt(read(tmp_path / "encrypted"), aad=b"other"))
    assert not await store.exists("invalid")


async def test_dishka():
    pytest.importorskip("dishka")
    from dishka import make_async_container

    from papilio_storage.aio import Storage
    from papilio_storage.aio.dishka import StorageProvider
    from papilio_storage.memory.aio import MemoryStorage

    a, b = MemoryStorage(), MemoryStorage()
    container = make_async_container(
        StorageProvider(a, component="a"), StorageProvider(b, component="b")
    )
    async with container:
        assert await container.get(Storage, component="a") is a
        assert await container.get(Storage, component="b") is b
