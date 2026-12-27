import pytest

from papilio_files.storage.local import LocalDir, LocalFile, LocalStorage
from papilio_files.storage.memory import MemoryStorage
from papilio_files.tools.exceptions import NotFoundExc


def test_local_sync(tmp_path):
    root = LocalDir(tmp_path / "a")
    target = tmp_path / "b"
    store = LocalStorage(root.root)
    root.create()
    store.write("folder/test", [b"1234"], parents=True)
    assert [item.key for item in store.list("folder/te")] == ["folder/test"]
    assert not list(store.list("missing/"))
    file = LocalFile(root.root / "folder/test")
    file.write_at(1, b"X")
    file.set_times(1000, 1000)
    assert list(root.find(min_size=4, modified_since=1000)) == [file.path]
    assert root.sync(target) == 1
    assert root.sync(target) == 0
    assert (target / "folder/test").read_bytes() == b"1X34"


def test_bulk_transfer(tmp_path):
    src = MemoryStorage()
    dst = LocalStorage(tmp_path)
    src.write("a", [b"abc"])
    results = src.move_many({"a": "b", "missing": "c"}, to=dst)
    assert isinstance(results["missing"], NotFoundExc)
    assert not src.exists("a")
    assert dst.exists_many(["b", "c"]) == {"b": True, "c": False}


@pytest.mark.anyio
async def test_async_bulk(store, source):
    await store.write("a", source(b"a"))
    await store.copy_many({"a": "b"})
    await store.move("b", "c")
    assert await store.exists_many(["a", "b", "c"]) == {"a": True, "b": False, "c": True}
