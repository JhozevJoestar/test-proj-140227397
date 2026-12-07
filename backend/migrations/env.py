from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from tycoon.database import database_url
from tycoon.models import Base


if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=Base.metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url(), poolclass=NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            # Coordinated startup for containers sharing the same database.
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(17442026)")
            context.run_migrations()
