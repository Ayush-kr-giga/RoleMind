from alembic import context
from sqlalchemy import create_engine
from config import DATABASE_URL
from database import Base
import models

config = context.config
connection = config.attributes.get("connection")

def run(conn):
    context.configure(connection=conn, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()

if context.is_offline_mode():
    raise RuntimeError("Use online migrations with a SQLite database.")
elif connection is not None:
    run(connection)
else:
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        run(conn)
    engine.dispose()
