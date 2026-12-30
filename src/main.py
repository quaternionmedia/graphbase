import hashlib
import os
import time

from fastapi import FastAPI, HTTPException, APIRouter
from pymongo import MongoClient
from pymongo.collection import Collection, ReturnDocument
from pymongo.errors import PyMongoError
import networkx as nx


graphdb = APIRouter()

# MONGODB_URI controls the connection.  Falls back to localhost for local dev;
# in Docker Compose the service is reachable at mongodb://mongodb:27017/.
_MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")

_client: MongoClient | None = None
_collection: Collection | None = None


def _get_collection() -> Collection:
    """Return the graph collection, connecting and creating the index on first call.

    Every route in this module goes through here (directly or via the other
    _get_*() helpers below), so this is the one place that needs to turn an
    unreachable MongoDB into a clean, catchable failure. MongoClient() itself
    doesn't block or raise -- the actual connection attempt happens lazily on
    the first real operation (index_information() here), which is where
    ServerSelectionTimeoutError previously surfaced as an unhandled
    exception: FastAPI's default handling for an *unhandled* exception
    produces a raw 500 with no CORS headers (CORSMiddleware only decorates
    normal, handled responses), which browsers report as an opaque CORS
    failure that masks the real "MongoDB isn't reachable" cause. Raising
    HTTPException instead keeps this on the normal, CORS-decorated response
    path and gives the client an actual, actionable error.
    """
    global _client, _collection
    if _collection is None:
        try:
            _client = MongoClient(_MONGO_URI, serverSelectionTimeoutMS=2000)
            db = _client["graphbase"]
            _collection = db["graph"]
            if "name_1" not in _collection.index_information():
                _collection.create_index("name", unique=True)
        except PyMongoError as exc:
            _client = None
            _collection = None
            raise HTTPException(
                status_code=503,
                detail=f"Graphbase unavailable: could not connect to MongoDB at {_MONGO_URI!r} ({exc})",
            ) from exc
    return _collection


def get_db():
    """Return the 'graphbase' Mongo database.

    Triggers lazy connection on first call.  Other modules (e.g. CacheService)
    can call this to get a collection in the same database without spinning up
    a second MongoClient.  Returns None if MongoDB is unreachable.
    """
    try:
        col = _get_collection()
        return col.database
    except Exception:
        return None


# ── Utility helpers ────────────────────────────────────────────────────────────

# The API's name for a graph's edges. networkx's own default is "links" or "edges"
# by version, so every call names it.
EDGES = "links"


def prepare_graph_data(name: str, graph_data: dict) -> dict:
    # A client on a networkx whose default is "edges" sends that.
    edges = graph_data[EDGES] if EDGES in graph_data else graph_data["edges"]
    return {"name": name, "nodes": graph_data["nodes"], "edges": edges}


def serialize_graph(name: str, graph: nx.Graph) -> dict:
    data = nx.node_link_data(graph, edges=EDGES)
    return {"name": name, "nodes": data["nodes"], "edges": data[EDGES]}


def deserialize_graph(document: dict) -> nx.Graph:
    data = {"nodes": document["nodes"], EDGES: document["edges"]}
    return nx.node_link_graph(data, edges=EDGES)


# ── History collection ─────────────────────────────────────────────────────────
# Each document stores one render snapshot keyed by (url_hash, captured_at).
# url_hash is the first 16 hex chars of SHA-256(url), matching CacheService's
# repo-key scheme so the two can be correlated by URL without storing the full URL
# in multiple places.  Entries are capped at MAX_HISTORY_ENTRIES per URL to
# prevent unbounded growth; oldest entries are pruned on each append.

MAX_HISTORY_ENTRIES = 20

_history: Collection | None = None


def _get_history() -> Collection:
    global _history
    if _history is None:
        col = _get_collection()
        _history = col.database["history"]
        if "url_hash_captured_1" not in _history.index_information():
            _history.create_index(
                [("url_hash", 1), ("captured_at", -1)],
                name="url_hash_captured_1",
            )
    return _history


def _url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


# ── Routes ─────────────────────────────────────────────────────────────────────

@graphdb.get("/")
async def root():
    return [route.path for route in graphdb.routes]


@graphdb.post("/graph/insert")
async def insert_graph(name: str, graph_data: dict):
    """Insert graph data (nx.node_link_data format) into the database."""
    col = _get_collection()
    if col.find_one({"name": name}):
        raise HTTPException(status_code=409, detail="Graph already exists")
    result = col.insert_one(prepare_graph_data(name, graph_data))
    return {"message": "Graph inserted successfully", "id": str(result.inserted_id)}


@graphdb.post("/graph/{name}")
async def create_graph(name: str):
    col = _get_collection()
    if col.find_one({"name": name}):
        raise HTTPException(status_code=400, detail="Graph already exists")
    col.insert_one(serialize_graph(name, nx.Graph()))
    return {"message": "Graph created successfully"}


@graphdb.get("/graph/{name}")
async def read_graph(name: str):
    """Read graph data; use nx.node_link_graph(result, edges="links") to reconstruct."""
    col = _get_collection()
    document = col.find_one({"name": name})
    if not document:
        raise HTTPException(status_code=404, detail="Graph not found")
    return nx.node_link_data(deserialize_graph(document), edges=EDGES)


@graphdb.get("/graphs")
async def list_graphs():
    col = _get_collection()
    return [doc["name"] for doc in col.find()]


@graphdb.post("/graph/{name}/node")
async def create_node(name: str, node_id: str):
    col = _get_collection()
    result = col.find_one_and_update(
        {"name": name},
        {"$addToSet": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node created successfully"}


@graphdb.post("/graph/{name}/edge")
async def create_edge(name: str, source: str, target: str):
    col = _get_collection()
    result = col.find_one_and_update(
        {"name": name},
        {"$addToSet": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Edge created successfully"}


@graphdb.delete("/graph/{name}/node")
async def delete_node(name: str, node_id: str):
    col = _get_collection()
    result = col.find_one_and_update(
        {"name": name},
        {"$pull": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node deleted successfully"}


@graphdb.delete("/graph/{name}/edge")
async def delete_edge(name: str, source: str, target: str):
    col = _get_collection()
    result = col.find_one_and_update(
        {"name": name},
        {"$pull": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Edge deleted successfully"}


@graphdb.delete("/graph/{name}")
async def delete_graph(name: str):
    col = _get_collection()
    result = col.delete_one({"name": name})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Graph deleted successfully"}


# ── Snapshot routes (full node+edge graph stored in gJGF-adjacent format) ─────
# A "snapshot" stores the fully-computed graph (positions + visual grammar)
# under a user-chosen name so it can be replayed instantly without re-streaming.
# Stored separately from both the graph collection (nx.node_link_data format)
# and the bookmarks collection (URL-only) to keep lifecycle contracts clear.

_snapshots: Collection | None = None


def _get_snapshots() -> Collection:
    global _snapshots
    if _snapshots is None:
        col = _get_collection()
        _snapshots = col.database["snapshots"]
        if "name_1" not in _snapshots.index_information():
            _snapshots.create_index("name", unique=True)
    return _snapshots


@graphdb.post("/snapshots")
async def save_snapshot(name: str, snapshot: dict):
    """Upsert a named graph snapshot: {nodes, edges, meta}."""
    col = _get_snapshots()
    # Computed fields go AFTER the spread so they cannot be overridden by body content.
    entry = {**snapshot, "name": name, "saved_at": int(time.time())}
    col.replace_one({"name": name}, entry, upsert=True)
    return {"message": "Snapshot saved", "name": name}


@graphdb.get("/snapshots")
async def list_snapshots():
    """List snapshot names + metadata (excludes node/edge payloads)."""
    col = _get_snapshots()
    return list(col.find({}, {"_id": 0, "nodes": 0, "edges": 0}))


@graphdb.get("/snapshots/{name}")
async def get_snapshot(name: str):
    """Retrieve a full snapshot including nodes and edges."""
    col = _get_snapshots()
    doc = col.find_one({"name": name}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return doc


@graphdb.delete("/snapshots/{name}")
async def delete_snapshot(name: str):
    """Delete a named snapshot."""
    col = _get_snapshots()
    result = col.delete_one({"name": name})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"message": "Snapshot deleted"}


# ── Bookmark routes (lightweight named source references) ──────────────────────
# A "bookmark" stores the parse inputs (GitHub URL + settings) under a
# user-chosen name so the user can re-stream a repo without re-typing the URL.
# Stored in a separate 'bookmarks' collection to keep it cleanly distinct from
# the full-graph data in 'graph'.

_bookmarks: Collection | None = None


def _get_bookmarks() -> Collection:
    global _bookmarks
    if _bookmarks is None:
        col = _get_collection()          # triggers the lazy MongoClient init
        _bookmarks = col.database["bookmarks"]
        if "name_1" not in _bookmarks.index_information():
            _bookmarks.create_index("name", unique=True)
    return _bookmarks


@graphdb.post("/bookmarks")
async def save_bookmark(name: str, url: str, layout: str = "compound_layout",
                        depth: int = 2, extensions: str = ""):
    """Save a named parse-source bookmark (URL + settings)."""
    bk = _get_bookmarks()
    import time
    entry = {
        "name": name,
        "url": url,
        "layout": layout,
        "depth": depth,
        "extensions": [e.strip() for e in extensions.split(",") if e.strip()],
        "saved_at": int(time.time()),
    }
    if bk.find_one({"name": name}):
        bk.replace_one({"name": name}, entry)
    else:
        bk.insert_one(entry)
    return {"message": "Bookmark saved", "name": name}


@graphdb.get("/bookmarks")
async def list_bookmarks():
    """List all saved bookmarks."""
    bk = _get_bookmarks()
    docs = list(bk.find({}, {"_id": 0}))
    return docs


@graphdb.delete("/bookmarks/{name}")
async def delete_bookmark(name: str):
    """Delete a named bookmark."""
    bk = _get_bookmarks()
    result = bk.delete_one({"name": name})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return {"message": "Bookmark deleted"}


# ── History routes ─────────────────────────────────────────────────────────────

@graphdb.post("/history")
async def append_history(url: str, entry: dict):
    """Append a render snapshot to the history for this URL.

    ``entry`` should be ``{nodes, edges, meta}`` in the same format as
    snapshots.  The backend assigns ``url_hash`` and ``captured_at``.
    Oldest entries are pruned once the per-URL cap is reached.
    """
    col = _get_history()
    h = _url_hash(url)
    ts = int(time.time())
    # Computed fields go AFTER the spread so they cannot be overridden by body content.
    col.insert_one({**entry, "url_hash": h, "url": url, "captured_at": ts})
    # Prune oldest beyond the cap (keep the MAX most recent)
    docs_to_keep = list(
        col.find({"url_hash": h}, {"_id": 1})
           .sort("captured_at", -1)
           .limit(MAX_HISTORY_ENTRIES)
    )
    # Always prune: delete everything not in the MAX most recent.
    # At exactly MAX entries this is a cheap no-op; over cap it removes the excess.
    keep_ids = [d["_id"] for d in docs_to_keep]
    col.delete_many({"url_hash": h, "_id": {"$nin": keep_ids}})
    return {"message": "History entry added", "url_hash": h, "captured_at": ts}


@graphdb.get("/history/{url_hash}")
async def list_history(url_hash: str):
    """List history entries for a URL hash (metadata only, no node/edge payloads)."""
    col = _get_history()
    docs = list(
        col.find(
            {"url_hash": url_hash},
            {"_id": 0, "nodes": 0, "edges": 0},
        ).sort("captured_at", -1)
    )
    return docs


@graphdb.get("/history/{url_hash}/{captured_at}")
async def get_history_entry(url_hash: str, captured_at: int):
    """Retrieve a specific history entry (full data including nodes and edges)."""
    col = _get_history()
    doc = col.find_one(
        {"url_hash": url_hash, "captured_at": captured_at},
        {"_id": 0},
    )
    if not doc:
        raise HTTPException(status_code=404, detail="History entry not found")
    return doc


@graphdb.delete("/history/{url_hash}/{captured_at}")
async def delete_history_entry(url_hash: str, captured_at: int):
    """Delete a specific history entry."""
    col = _get_history()
    result = col.delete_one({"url_hash": url_hash, "captured_at": captured_at})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="History entry not found")
    return {"message": "History entry deleted"}


if __name__ == "__main__":
    import uvicorn

    app = FastAPI()
    app.include_router(graphdb)
    uvicorn.run(app, host="0.0.0.0", port=8000)
