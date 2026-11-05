"""How I open a connection to the database.

Every connection in the project comes from here, so the two settings below are
set once instead of being remembered at each call site.
"""

import sqlite3
from pathlib import Path


DB_PATH = Path(__file__).resolve().parents[2] / 'tagforge.db'


def get_connection(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Open the database with named rows and foreign keys enabled.

    SQLite leaves foreign keys off by default, per connection, so a connection
    opened anywhere else would silently accept the orphan rows my schema is
    written to prevent. Row objects give me dict-style access to columns, which
    is what the repository layer hands upward.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn