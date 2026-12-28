"""SQLAlchemy sessions and versioned migrations."""
from functools import lru_cache
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from config import DATABASE_URL, ROOT_DIR

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {})
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

def migrate():
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(ROOT_DIR / "alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")

@lru_cache(maxsize=1)
def init_db():
    migrate()

def get_session():
    return SessionLocal()
