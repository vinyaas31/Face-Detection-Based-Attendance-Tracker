"""
Shared database configuration.
All modules import get_engine() from here to avoid repeating connection strings.
"""

from sqlalchemy import create_engine

DATABASE_URL = "mysql+pymysql://root:@127.0.0.1/attendance"

_engine = None


def get_engine():
    """Return a shared SQLAlchemy engine (lazy-init singleton)."""
    global _engine
    if _engine is None:
        _engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    return _engine
