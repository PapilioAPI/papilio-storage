import pytest

sdk = pytest.importorskip("opendal")


def test_remote():
    from papilio_files.storage.remote import RemoteStorage
    from papilio_files.tools.exceptions import AlreadyExistsExc

    store = RemoteStorage(sdk.Operator("memory"), memory=1)
    store.write("a/b", [b"1234"])
    assert [x.key for x in store.list("a/")] == ["a/b"]
    with pytest.raises(AlreadyExistsExc):
        store.write("a/b", [b"new"])
    with store.open("a/b", offset=1, length=2) as data:
        assert b"".join(data) == b"23"


@pytest.mark.anyio
async def test_remote_async(source):
    from papilio_files.storage.remote.aio import RemoteStorage

    store = RemoteStorage(sdk.AsyncOperator("memory"), memory=1)
    await store.write("a/b", source(b"abc"))
    assert [x.key async for x in store.list("a/")] == ["a/b"]
    async with store.open("a/b") as chunks:
        assert [x async for x in chunks] == [b"abc"]
    await store.delete("a/b")
    assert not await store.exists("a/b")


@pytest.mark.parametrize(
    ("backend", "config"),
    [
        ("gcs", {"bucket": "sample"}),
        ("azblob", {"container": "sample", "endpoint": "https://sample.blob.core.windows.net"}),
        ("webdav", {"endpoint": "http://127.0.0.1:8500"}),
    ],
)
def test_native_capabilities(backend, config):
    for factory in (sdk.Operator, sdk.AsyncOperator):
        capabilities = factory(backend, **config).capability()
        assert capabilities.read and capabilities.write and capabilities.delete
        assert capabilities.write_with_if_not_exists
