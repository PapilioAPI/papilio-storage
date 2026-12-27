from collections.abc import AsyncGenerator

import pytest

from papilio_files.storage.local.aio import LocalDir, LocalFile, LocalStorage, SpooledTemporaryFile
from papilio_files.tools.exceptions import NotFoundExc, StorageExc

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("key", ["../x", "/x", "a//x", "a/../x", ".papilio-tmp-x"])
async def test_reject_unsafe_keys(tmp_path, key, source):
    with pytest.raises(ValueError):
        await LocalStorage(tmp_path).write(key, source(b"x"))


async def test_no_follow(tmp_path, source):
    (tmp_path / "redirect").symlink_to(tmp_path.parent)
    with pytest.raises(StorageExc):
        await LocalStorage(tmp_path).write("redirect/escape", source(b"x"), parents=True)


async def test_parent_policy(tmp_path, source):
    store = LocalStorage(tmp_path)
    with pytest.raises(NotFoundExc):
        await store.write("a/b", source(b"x"))
    await store.write("a/b", source(b"x"), parents=True)
    assert [obj.key async for obj in store.list("a/")] == ["a/b"]


async def test_append_and_truncate(tmp_path):
    file = LocalFile(tmp_path / "x")
    await file.write(b"a\n")
    await file.append(b"bc")
    await file.truncate(3)
    assert [line async for line in file.lines()] == ["a\n", "b"]
    assert await file.read(offset=2) == b"b"


async def test_directory(tmp_path):
    directory = LocalDir(tmp_path / "d")
    await directory.create()
    await LocalFile(directory.root / "x.txt").write(b"abc", atomic=False)
    assert await directory.size() == 3
    assert [path.name async for path in directory.glob("*.txt")] == ["x.txt"]
    assert (await directory.disk_usage()).total > 0
    await directory.copy(tmp_path / "other")
    await directory.delete(recursive=True)
    assert (tmp_path / "other/x.txt").read_bytes() == b"abc"


async def test_links(tmp_path):
    file = LocalFile(tmp_path / "x")
    await file.write(b"x")
    await file.chmod(0o600)
    await file.link(tmp_path / "link")
    assert (tmp_path / "link").stat().st_ino == (await file.stat()).st_ino


async def test_spool():
    async with SpooledTemporaryFile(max_size=3) as file:
        await file.write(b"content")
        await file.seek(0)
        assert await file.read() == b"content"


async def test_read_directory_and_symlink(tmp_path):
    store = LocalStorage(tmp_path)
    (tmp_path / "sub").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "sub")
    with pytest.raises(ValueError):
        async with store.open("sub"):
            pytest.fail("directory returned as a file")
    with pytest.raises(StorageExc):
        async with store.open("link"):
            pytest.fail("symlink followed")


async def test_interrupted_write(tmp_path):
    import asyncio

    started = asyncio.Event()

    async def source() -> AsyncGenerator[bytes, None]:
        yield b"x"
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(LocalStorage(tmp_path).write("key", source()))
    await asyncio.wait_for(started.wait(), 5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not list(tmp_path.iterdir())


async def test_mapped_and_locked(tmp_path):
    pytest.importorskip("portalocker")
    from papilio_files.storage.local import LocalFile as File

    file = File(tmp_path / "data")
    file.write(b"abc", fsync=True)
    with file.lock(timeout=0), file.mapped(writable=True) as view:
        view[0] = ord("d")
    assert file.read() == b"dbc"
