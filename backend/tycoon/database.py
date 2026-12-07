import os
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool


def database_url():
    url = make_url(os.environ["DATABASE_URL"])
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    return url


@lru_cache
def sessions():
    return sessionmaker(
        create_engine(database_url(), poolclass=NullPool),
        autoflush=False, expire_on_commit=False,
    )


def session_dependency():
    if not os.getenv("DATABASE_URL"):
        raise HTTPException(503, "Задайте DATABASE_URL в настройках сервера.")
    with sessions()() as db:
        yield db
