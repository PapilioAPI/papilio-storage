

from papilio_files import PDF, FilePolicy
from papilio_files.detection import detect_file

from papilio_storage.local import LocalFile, LocalStorage
from papilio_storage.memory import MemoryStorage


def test_local_and_memory(tmp_path):
    store = LocalStorage(tmp_path)
    memory = MemoryStorage()
    stream = FilePolicy(accept=(PDF,)).open([b"%PD", b"F-1.6\n"])
    store.write("docs/file", stream, parents=True)
    assert detect_file(tmp_path / "docs/file") == PDF
    store.copy("docs/file", "other", to=memory)
    with memory.open("other", length=4) as data:
        assert b"".join(data) == b"%PDF"
    assert store.delete_many(["docs/file"]) == {}


def test_bulk_paths(tmp_path):
    from papilio_storage.local import copy_many, delete_many, move_many, stat_many

    src = tmp_path / "a"
    dst = tmp_path / "b"
    other = tmp_path / "c"
    LocalFile(src).write_text("متن")
    assert not copy_many({src: dst})
    assert not move_many({dst: other})
    assert LocalFile(other).read_text() == "متن"
    assert stat_many([src])[src] == src.stat()
    assert not delete_many([src, other])
