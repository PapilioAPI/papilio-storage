# Papilio Storage architecture

Read and write through memory, local, S3, SFTP and remote stores. Use a single store or an application-owned named collection.

## Usage boundary

Configure each destination independently. Test with memory, then choose local storage or a remote client and manage its lifetime explicitly.

## Package boundary

The repository builds `papilio_storage` from the directory of the same name at the repository root. Start at [the public API](papilio_storage/__init__.py).

The package groups its public code under `aio`, `dishka.py`, `local`, `memory`, `remote`, `s3`, `sftp`.

## Family dependencies

```mermaid
graph LR
    papilio-storage --> papilio-files

```

## Import migration

This project owns the `storage` functionality extracted from `papilio-files`. Import it through `papilio_storage`. [See usage](docs/README.md).

## Bounded reads

SFTP and OpenDAL select the file handle and starting offset. The shared range reader limits the next request to the remaining bytes and counts the bytes actually returned. Local and S3 keep their native read paths.
