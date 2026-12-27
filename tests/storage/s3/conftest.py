from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from papilio_files.storage.s3.aio import S3Storage

import os
from uuid import uuid4

import pytest


@pytest.fixture
async def remote() -> AsyncGenerator[S3Storage, None]:
    url = os.getenv("PAPILIO_TEST_S3_URL")
    if not url:
        pytest.skip("Run scripts/test-s3.sh for MinIO")
    from papilio_files.storage.s3.aio import S3Storage

    bucket = "files-" + uuid4().hex
    async with S3Storage.connect(
        bucket,
        endpoint_url=url,
        region_name="us-east-1",
        aws_access_key_id="minioadmin",
        aws_secret_access_key="minioadmin",
        part_size=5 * 1024**2,
    ) as store:
        await store.native.create_bucket(Bucket=bucket)
        try:
            yield store
        finally:
            await store.delete_many([obj.key async for obj in store.list()])
            await store.native.delete_bucket(Bucket=bucket)
