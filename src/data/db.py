"""Database access. Every query in the project goes through SQLAlchemy Core with bound
parameters; SQL is never built by string concatenation and never comes from a model."""
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from src import config


def get_engine(db_path=None) -> Engine:
    path = Path(db_path or config.DB_PATH)
    # NullPool closes each SQLite file handle when its connection closes; Windows
    # cannot delete a database file that a pooled connection still holds open.
    engine = create_engine(f"sqlite:///{path}", future=True, poolclass=NullPool)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):  # enforce foreign keys on every connection
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.close()

    return engine
