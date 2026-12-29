<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="540" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
  <p dir="ltr">
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CHANGELOG.md"><img alt="Repository version 0.0.1" src="https://img.shields.io/badge/version-0.0.1-2458B8"></a>
    <a href="https://pypi.org/project/papilio-storage/"><img alt="PyPI" src="https://img.shields.io/pypi/v/papilio-storage?color=2458B8"></a>
    <a href="https://t.me/papilio_framework"><img alt="Papilio Telegram channel" src="https://img.shields.io/badge/Telegram-Papilio-26A5E4?logo=telegram&amp;logoColor=white"></a>
    <a href="https://pypi.org/project/papilio-storage/"><img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&amp;logoColor=white"></a>
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-7C3AED"></a>
  </p>
  <p>
    <a href="https://github.com/PapilioAPI/papilio-storage/tree/main/docs">Documentation</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/releases">Releases</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CHANGELOG.md">Changelog</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CONTRIBUTING.md">Contributing</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/issues">Issues</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/README.fa.md">فارسی</a>
  </p>
</div>

Read and write through memory, local, S3, SFTP and remote stores. Use a single store or an application-owned named collection.

Configure each destination independently. Test with memory, then choose local storage or a remote client and manage its lifetime explicitly.

## Installation

```sh
python -m pip install papilio-storage
```

## Quickstart

Write two chunks, then read a five-byte range starting at offset six. The result is world.

```python
from papilio_storage.memory import MemoryStorage

store = MemoryStorage()
store.write("notes/hello", [b"hello ", b"world"])
with store.open("notes/hello", offset=6, length=5) as chunks:
    assert b"".join(chunks) == b"world"
```

## Optional features

`remote`, `sftp`, `sftp-aio`, `local`, `local-aio`, `s3`, `s3-aio`, `watch`, `dishka`, `all`

```sh
python -m pip install "papilio-storage[remote]"
```

## Guides

- [Storage](https://github.com/PapilioAPI/papilio-storage/blob/main/docs/storage.md)

## Related packages

[`papilio-files`](https://github.com/PapilioAPI/papilio-files) · [All Papilio packages](https://github.com/PapilioAPI/papilio#explore-the-ecosystem)

## License

This project is distributed under the [MIT License](https://github.com/PapilioAPI/papilio-storage/blob/main/LICENSE).

---

[Architecture](https://github.com/PapilioAPI/papilio-storage/blob/main/ARCHITECTURE.md) · [Contributing](https://github.com/PapilioAPI/papilio-storage/blob/main/CONTRIBUTING.md) · [Security](https://github.com/PapilioAPI/papilio-storage/blob/main/SECURITY.md)
