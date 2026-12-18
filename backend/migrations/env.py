from alembic import context

from app.db import get_engine
from app.models import Base

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported. Run against a database.")

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
