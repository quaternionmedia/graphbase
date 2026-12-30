"""
graphbase — public surface for the graphbase submodule.

Callers inside codecarto should import from here, not from
``graphbase.src.main`` directly, so that internal restructuring of the
submodule does not ripple into the parent package.

Exported names
--------------
``graphdb``   The FastAPI APIRouter that codecarto mounts at ``/db``.
``get_db``    Returns the live MongoDB database (lazy-initialised on first
              call; returns ``None`` if the connection cannot be established
              within the 2-second timeout — callers must handle ``None``).
"""

from graphbase.src.main import graphdb, get_db

__all__ = ["graphdb", "get_db"]
