# Papilio Storage guide

Read and write through memory, local, S3, SFTP and remote stores. Use a single store or an application-owned named collection.

```python
from papilio_storage.memory import MemoryStorage

store = MemoryStorage()
store.write("note", [b"hello"])
assert store.exists("note")
```

## Guides

- [Storage](storage.md)

## Optional dependencies

- `remote` — `opendal>=0.48,<0.49`, `anyio>=4.12,<5`
- `sftp` — `paramiko>=4,<6`
- `sftp-aio` — `asyncssh>=2.22,<3`
- `local` — `portalocker>=3,<4`, `watchfiles>=1,<2`
- `local-aio` — `anyio>=4.12,<5`, `papilio-storage[local]`
- `s3` — `boto3>=1.40,<2`
- `s3-aio` — `aiobotocore>=3.10,<4`, `anyio>=4.12,<5`
- `watch` — `watchfiles>=1,<2`
- `dishka` — `dishka>=1.8,<2`
- `all` — `papilio-storage[dishka,local,local-aio,remote,s3,s3-aio,sftp,sftp-aio,watch]`
