<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="540" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
  <p>Local, in-memory and remote file storage including S3 and SFTP.</p>

[فارسی](README.fa.md) · [Verification plan](tests/README.md) · [MIT](LICENSE)

</div>

## Development status

This private scaffold provides an importable package for Python 3.11+.
The feature API is still in design.

[Existing implementation](https://github.com/PapilioAPI/papilio-files/tree/main/src/papilio_files/storage)

## Local installation

Run these commands from the repository root in a virtual environment.

```sh
python -m pip install .
python -c "import papilio_storage"
```

A successful import exits silently.
