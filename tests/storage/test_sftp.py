from collections.abc import AsyncGenerator

import anyio
import pytest

ssh = pytest.importorskip("asyncssh")
paramiko = pytest.importorskip("paramiko")
pytestmark = pytest.mark.anyio


class Server(ssh.SSHServer):
    def begin_auth(self, username):
        return False


@pytest.fixture
async def endpoint(tmp_path) -> AsyncGenerator[int, None]:
    host = ssh.generate_private_key("ssh-ed25519")
    async with await ssh.listen(
        "127.0.0.1",
        0,
        server_factory=Server,
        server_host_keys=[host],
        sftp_factory=lambda chan: ssh.SFTPServer(chan, chroot=str(tmp_path)),
    ) as server:
        yield server.get_port()


async def test_async_sftp(endpoint, source):
    from papilio_files.storage.sftp.aio import SFTPStorage

    async with (
        ssh.connect("127.0.0.1", endpoint, username="test", known_hosts=None) as conn,
        conn.start_sftp_client() as client,
    ):
        store = SFTPStorage(client, "/")
        await store.write("a", source(b"abc"))
        async with store.open("a", offset=1) as data:
            assert [x async for x in data] == [b"bc"]
        assert [x.key async for x in store.list()] == ["a"]
        await store.delete("a")
        assert not await store.exists("a")


async def test_sync_sftp(endpoint):
    from papilio_files.storage.sftp import SFTPStorage

    def run():
        with paramiko.Transport(("127.0.0.1", endpoint)) as conn:
            conn.start_client(timeout=5)
            conn.auth_none("test")
            with conn.open_sftp_client() as client:
                store = SFTPStorage(client, "/")
                store.write("a", [b"abc"])
                with store.open("a", offset=1) as data:
                    assert b"".join(data) == b"bc"
                assert [x.key for x in store.list()] == ["a"]
                store.delete("a")
                assert not store.exists("a")

    await anyio.to_thread.run_sync(run)
