"""Alembic 실행 환경. DB 주소는 DATABASE_URL (docker compose 안에서는 compose가 넣어 준다)."""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from server.db.models import Base

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

URL = context.config.attributes.get("url") or os.environ["DATABASE_URL"]


def run_migrations_offline() -> None:
    context.configure(url=URL, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with create_engine(URL).connect() as conn:
        context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
