"""Database access. Every query in the project goes through SQLAlchemy Core with bound
parameters; SQL is never built by string concatenation and never comes from a model."""
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine

from src import config


def get_engine(db_path=None) -> Engine:
    path = Path(db_path or config.DB_PATH)
    engine = create_engine(f"sqlite:///{path}", future=True)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):  # enforce foreign keys on every connection
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.close()

    return engine
