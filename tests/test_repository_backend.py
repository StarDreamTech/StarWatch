"""调度器可以选择内存存储，便于没有 MongoDB 时做本地试验。"""

from fastapi.testclient import TestClient

from starwatch_scheduler.config import Settings
from starwatch_scheduler.main import create_app
from starwatch_scheduler.memory_store import MemoryRepository
from starwatch_scheduler.mongo_store import MongoRepository


def test_default_backend_is_mongo() -> None:
    settings = Settings(repository_backend="mongo")
    app = create_app(settings)
    assert isinstance(app.state.repo, MongoRepository)


def test_memory_backend_skips_mongo() -> None:
    settings = Settings(repository_backend="memory", scheduler_enabled=False)
    app = create_app(settings)
    assert isinstance(app.state.repo, MemoryRepository)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["mongo"] == "skipped"


async def test_remove_only_legacy_history_ttl() -> None:
    from unittest.mock import AsyncMock

    from starwatch_scheduler.mongo_store import _remove_legacy_expiry

    collection = AsyncMock()
    old = {"key": [("created_at", 1)], "expireAfterSeconds": 2592000}
    collection.index_information.return_value = {"created_at_ttl": old, "other": old}
    await _remove_legacy_expiry(collection)
    collection.drop_index.assert_awaited_once_with("created_at_ttl")
    collection.reset_mock()
    for indexes in (
        {},
        {"other": old},
        {"created_at_ttl": {"key": [("created_at", 1)]}},
        {"created_at_ttl": {**old, "key": [("different", 1)]}},
    ):
        collection.index_information.return_value = indexes
        await _remove_legacy_expiry(collection)
    collection.drop_index.assert_not_awaited()


async def test_legacy_expiry_migration_handles_concurrent_start() -> None:
    from unittest.mock import AsyncMock

    import pytest
    from pymongo.errors import OperationFailure

    from starwatch_scheduler.mongo_store import _remove_legacy_expiry

    collection = AsyncMock()
    collection.index_information.return_value = {
        "created_at_ttl": {"key": [("created_at", 1)], "expireAfterSeconds": 86400},
    }
    collection.drop_index.side_effect = OperationFailure("already removed", code=27)
    await _remove_legacy_expiry(collection)
    collection.drop_index.side_effect = OperationFailure("not permitted", code=13)
    with pytest.raises(OperationFailure):
        await _remove_legacy_expiry(collection)
