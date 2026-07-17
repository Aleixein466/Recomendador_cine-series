"""
config/alembic_config.py
Configuración de Alembic para migraciones futuras de la base de datos.

Uso:
    alembic init migrations
    alembic revision --autogenerate -m "descripcion del cambio"
    alembic upgrade head
"""
# alembic.ini (contenido para copiar como archivo)
ALEMBIC_INI = """
[alembic]
script_location = migrations
prepend_sys_path = .
version_path_separator = os

sqlalchemy.url = postgresql://postgres:cineagent123@localhost:5432/cineagent

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = [sys.stderr]
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
"""

# env.py para Alembic (copiar en migrations/env.py)
ALEMBIC_ENV = """
import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine
from alembic import context

config = context.config
fileConfig(config.config_file_name)

from backend.database.models import Base
from config.settings import settings

target_metadata = Base.metadata


def run_migrations_offline():
    url = settings.DATABASE_URL
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    connectable = create_async_engine(settings.DATABASE_URL, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
"""

if __name__ == "__main__":
    print("Contenido de alembic.ini:")
    print(ALEMBIC_INI)
    print("\nContenido de migrations/env.py:")
    print(ALEMBIC_ENV)
