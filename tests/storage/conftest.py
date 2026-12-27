import pytest

from papilio_files.storage.local.aio import LocalStorage
from papilio_files.storage.memory.aio import MemoryStorage


@pytest.fixture(params=["local", "memory"])
def store(request, tmp_path):
    return LocalStorage(tmp_path) if request.param == "local" else MemoryStorage()
