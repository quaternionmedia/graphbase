"""
graphbase package root.

Re-exports the public surface from ``graphbase.src`` so callers can write::

    from graphbase import graphdb, get_db

without reaching into internal sub-paths.
"""

from graphbase.src.main import graphdb, get_db

__all__ = ["graphdb", "get_db"]
