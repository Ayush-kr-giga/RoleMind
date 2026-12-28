import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from alembic import command
from alembic.config import Config
import database

@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path/"test.db"),
                           connect_args={"check_same_thread":False})
    @event.listens_for(engine,"connect")
    def fk(conn, record):
        conn.execute("PRAGMA foreign_keys=ON")
    cfg = Config("alembic.ini")
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg,"head")
    monkeypatch.setattr(database,"engine",engine)
    monkeypatch.setattr(database,"SessionLocal",sessionmaker(bind=engine,expire_on_commit=False))
    database.init_db.cache_clear()
    yield engine
    database.init_db.cache_clear()
    engine.dispose()
