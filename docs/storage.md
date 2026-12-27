# Storage

All stores support write, open, head, exists, list, copy, delete and delete_many.
Writes are create-only by default. Pass `overwrite=True` to replace.
A write returns ObjectInfo. Use head for backend metadata after publication.
An open context owns the handle even if the caller stops reading early.
A bulk delete returns failures by key. Whole-request failures raise.

~~~python
from papilio_files.storage.local.aio import LocalStorage
from papilio_files.storage.s3.aio import S3Storage


async def backup(client, root, bucket, key):
    local = LocalStorage(root)
    remote = S3Storage(client, bucket)
    await local.copy(key, key, to=remote)
    async with remote.open(key, offset=0, length=128) as stream:
        return b"".join([part async for part in stream])
~~~

## Local

Use LocalFile and LocalDir with trusted paths. They follow OS conventions for
links, move and rename, including native replacement behavior. LocalFile.read()
without a length loads the full file. For large inputs use read(path) from the
package root. LocalFile.write accepts atomic, overwrite and parents separately.
LocalFile also supports lines, append, truncate, copy, link, chmod, stat and delete.
LocalDir provides create, exists, glob, copy, size, disk_usage and delete. Recursive
removal requires an explicit flag. Watch changes with `async for changes in watch(root)`.
The temporary file and directory exports use AnyIO's async context managers.

LocalStorage uses a trusted existing POSIX root with no-follow directory handles.
Create it explicitly with `await local.directory.create()`. It rejects absolute keys,
dot segments, backslashes and reserved temporary names. Pass parents=True on write
to create intermediate directories. The storage write publishes a complete file
by hard link or replace on the same filesystem. This requires hard-link support
for create-only writes and does not guarantee durability after power loss.

## Multiple destinations

~~~python
from papilio_files.storage.aio import Storages
from papilio_files.storage.s3.aio import S3Storage


async def replicate(primary, bucket, key, options):
    async with Storages({"primary": primary}) as stores:
        destination = await stores.enter("backup", S3Storage.connect(bucket, **options))
        await stores.get("primary").copy(key, key, to=destination)
~~~

The collection borrows primary and closes backup. Join connection tasks before
exiting the context. Reuse an existing SDK client with S3Storage(client, bucket)
for each bucket. Supply endpoint_url, region_name and other native options to
connect. Import StorageProvider from papilio_files.storage.dishka. Use StorageProvider(store, component="media") for Dishka injection.
The application closes borrowed clients.

## S3

Small uploads use PutObject. Larger ones upload parts sequentially with bounded
buffering and abort on failure. Default parts are 8 MiB. Choose part_size for
the largest expected object, allowing at most 10,000 parts. Endpoints must honor
conditional writes, including CompleteMultipartUpload. For explicit control use
`upload = await store.multipart.begin(key)`, then `await upload.send(number, data)`.
Persist upload.upload_id to resume with store.multipart.resume(key, upload_id).
Complete with `await upload.complete(await upload.parts())` or call abort.
Callers own cleanup for manual uploads. Configure bucket lifecycle rules for crashes.

Use presign(key, expires=900) for GET or method="put_object" for PUT. A signed
PUT follows the endpoint's replacement rules. Treat these URLs as credentials.
Buckets(client) manages creation, versioning and empty bucket deletion. Iterate
versions(client, bucket) for data versions. Delete markers are excluded.
Pass version= to head, open or delete. A delete without a version can create a marker.
Use store.native for other SDK operations.

## Installation and ownership

Choose s3 for boto3 or s3-aio for aiobotocore. The same names live in
papilio_files.storage.s3 and papilio_files.storage.s3.aio. The examples above
use the asynchronous imports. Use storage.dishka and storage.aio.dishka for
the corresponding StorageProvider. Close borrowed clients after their last use.

LocalFile.path and LocalDir.root are pathlib paths for native operations. Local
watchers report the change types supported by watchfiles. A rename can appear as
a removal and addition. The local extra provides watchers and advisory locks.
LocalFile.mapped and lock are synchronous context managers. The bulk helpers
stat_many, copy_many, move_many and delete_many work with trusted Path objects.
Move and rename follow OS destination semantics. LocalFile.write supports fsync
for file data. This does not sync the containing directory.

## Native S3 features

The store exposes tags, set_tags, presign_post and presign_part. Pass common
PutObject/CreateMultipartUpload arguments such as ContentType, Metadata,
ServerSideEncryption and SSEKMSKeyId to write. Use the native API when parts
need separate options (for example SSE-C). For lifecycle, policy, ACL, CORS,
notifications and public access controls use the SDK client on store.native.
Endpoint support and IAM permissions govern these operations.

~~~python
def inspect_bucket(store):
    sdk = store.native
    return sdk.get_bucket_location(Bucket=store.bucket)


async def read_cors(store):
    cors = await store.native.get_bucket_cors(Bucket=store.bucket)
    return cors
~~~

## Bulk operations

`head_many(keys)` and `exists_many(keys)` return a mapping by key.
`copy_many({"a": "b"}, to=destination)` and move_many return an ObjectInfo
or exception per source key. A move copies before deleting. It is not atomic.
Use non-overlapping keys when moving batches. If deletion fails, both copies can remain.
`LocalDir.differences(target)` yields changed or missing relative paths.
`LocalDir.sync(target)` copies those files and retains unrelated destination files.
Use trusted, disjoint directories. LocalFile.write_at modifies an existing file in place.

## S3 transfers

The default upload is sequential. To bound simultaneous part requests, pass
`concurrency=3` to an async write. For a synchronous write also supply your own
ThreadPoolExecutor as `executor`. The library borrows it. Allow memory for each
in-flight part, the current input chunk, SDK buffers and part receipts.
Use multipart.pending to inspect unfinished uploads. Explicit uploads belong
to the caller until complete or abort. Use ranges to read sequential HTTP byte
ranges guarded by the object ETag. An ETag is not a content digest.

Stores sharing one SDK client copy server-side. For a known source bucket use
`dest.copy_from(bucket, source, target)`. Create-only copies of nonempty objects
use conditional multipart completion. Empty objects use conditional PutObject.
Explicit overwrite can use CopyObject. Multipart copies carry user metadata
and content type. Supply other upload options explicitly. Object tags and ACLs
are not generally preserved. Check endpoint support for conditional writes.

## Multiple remote destinations

Install remote for OpenDAL. Create one operator per configuration and keep
ownership of credentials, transport settings and client lifetime in your code.

~~~python
from opendal import Operator
from papilio_files.storage.remote import RemoteStorage


def destinations(azure, google, dav):
    return (
        RemoteStorage(Operator("azblob", **azure)),
        RemoteStorage(Operator("gcs", **google)),
        RemoteStorage(Operator("webdav", **dav)),
    )
~~~

Use AsyncOperator with storage.remote.aio.RemoteStorage for async I/O.
Provider support for exclusive creation, listing and ranges varies. Exclusive
writes require backend support. Input is spooled before remote publication.
Use memory= to choose the in-memory threshold. Provision temporary disk space
for larger inputs. Network failures are subject to the backend's guarantees.

Install sftp or sftp-aio independently. Use storage.sftp.SFTPStorage(client, root) with an authenticated Paramiko
SFTPClient, or storage.sftp.aio.SFTPStorage with AsyncSSH. Configure host-key
verification on the connection. root is a trusted remote directory. Restrict
server permissions and symlinks independently. The caller closes the client.

## Capacity and transfers

LocalDir.available(quota=...) returns a point-in-time estimate using logical
directory size and filesystem free space. Simultaneous writers need external
coordination for strict quotas. sparse creates a new file, allocated reports
POSIX block usage and duplicates groups same-size candidates by SHA-256.

S3Storage.download yields ranges in order. Supply offset and a prior etag or
version for resume. concurrency bounds simultaneous ranges. A sync caller
supplies an executor when requesting parallelism. Async downloads keep a bounded queue of range requests. Close the generator
when stopping early to cancel pending work. Budget memory for concurrency times range size. Configure retries and
connection limits with the native client's Config. Use streams.throttle for
byte pacing. The Buckets API exposes lifecycle, encryption and object lock.
Review retention and versioning requirements before changing bucket policies.

~~~python
def multipart(store, key, payload):
    upload = store.multipart.begin(key, ChecksumAlgorithm="SHA256")
    part = upload.send(1, payload)
    upload.complete([part])
~~~

Persist the upload ID and algorithm for resume. Use
store.multipart.resume(key, upload_id, checksum="SHA256") and recover part
receipts with parts(). Abort abandoned uploads explicitly or configure a
lifecycle rule. Retain the full receipts, including checksums.
