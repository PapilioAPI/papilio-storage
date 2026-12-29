<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="1120" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
</div>

[فارسی](README.fa.md) · [Guides](docs/README.md) · [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

Read and write through memory, local, S3, SFTP and remote stores. Use a single store or an application-owned named collection.

Configure each destination independently. Test with memory, then choose local storage or a remote client and manage its lifetime explicitly.

## Install from a checkout

Python >=3.11 · Run from the repository root in a virtual environment.

```sh
python -m pip install "papilio-files @ git+https://github.com/PapilioAPI/papilio-files.git@main" .
```

Git installs the related packages from their main branches. Pin each reference to a commit for reproducible builds.

## Example

```python
from papilio_storage.memory import MemoryStorage

store = MemoryStorage()
store.write("note", [b"hello"])
assert store.exists("note")
```

## Optional features

`remote`, `sftp`, `sftp-aio`, `local`, `local-aio`, `s3`, `s3-aio`, `watch`, `dishka`, `all`

Example installation

```sh
python -m pip install "papilio-files @ git+https://github.com/PapilioAPI/papilio-files.git@main" ".[remote]"
```

## Related packages

[`papilio-files`](https://github.com/PapilioAPI/papilio-files) · [All Papilio packages](https://github.com/PapilioAPI/papilio#explore-the-ecosystem)

[Usage and configuration](docs/README.md) · [GitHub Issues](https://github.com/PapilioAPI/papilio-storage/issues)
