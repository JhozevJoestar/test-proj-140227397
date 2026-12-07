import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from tycoon.catalog import seed
from tycoon.models import Base


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'game.sqlite'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    maker = sessionmaker(engine, autoflush=False, expire_on_commit=False)
    with maker.begin() as db:
        seed(db)
        db.flush()
        seed(db)
    yield maker
    engine.dispose()
