"""Regression test for graceful degradation when MongoDB is unreachable.

Deliberately points MONGODB_URI at a port nothing is listening on and
never starts a real MongoDB instance -- the point of this test is the
unreachable case, not the happy path already covered by
test_graphbase.py (which requires a live database).
"""
import importlib

from fastapi import FastAPI
from fastapi.testclient import TestClient


def _client_with_unreachable_mongo() -> TestClient:
    import os

    os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:1/"

    from src import main as graphbase_main

    importlib.reload(graphbase_main)
    # A bare APIRouter (unlike test_graphbase.py's TestClient(graphdb)) has
    # no exception-to-JSON handling of its own -- only a full FastAPI app
    # does, which is how this router is actually mounted in production
    # (codecarto/main.py's app.include_router(...)). Testing against the
    # router directly would let HTTPException propagate as a raw Python
    # exception instead of the 503 JSON response a real client sees.
    app = FastAPI()
    app.include_router(graphbase_main.graphdb)
    return TestClient(app)


def test_route_returns_503_not_a_raw_500_when_mongo_unreachable():
    client = _client_with_unreachable_mongo()
    response = client.get("/graphs")

    assert response.status_code == 503
    body = response.json()
    assert "detail" in body
    assert "MongoDB" in body["detail"]


def test_get_db_still_returns_none_on_unreachable_mongo():
    """get_db() (used by codecarto's CacheService to share one MongoClient)
    already catches broadly and returns None on failure -- confirm that
    contract still holds now that _get_collection() raises HTTPException
    instead of letting the raw pymongo error propagate."""
    import os

    os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:1/"

    from src import main as graphbase_main

    importlib.reload(graphbase_main)
    assert graphbase_main.get_db() is None
