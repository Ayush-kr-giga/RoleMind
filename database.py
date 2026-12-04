"""SQLAlchemy setup and small database helpers."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

def init_db() -> None:
    import models  # noqa: F401 - register tables before create_all
    Base.metadata.create_all(bind=engine)

def get_session():
    return SessionLocal()
