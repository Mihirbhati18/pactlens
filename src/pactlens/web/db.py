"""Database connection and schema."""
import os
from importlib.resources import files

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def connect(url: str | None = None) -> ConnectionPool:
    """Open a pool and create any missing tables. Each borrowed connection is one transaction."""
    url = url or os.environ.get('DATABASE_URL')
    if not url:
        raise SystemExit('Set DATABASE_URL, for example postgresql://user:password@localhost:5432/pactlens')
    # Holds no idle connections and checks each one before use, so a hosted database can go to sleep.
    pool = ConnectionPool(url, min_size=0, max_size=8, kwargs={'row_factory': dict_row}, open=True,
                          check=ConnectionPool.check_connection)
    with pool.connection() as db:
        db.execute('select pg_advisory_xact_lock(7025)')  # the API and worker may start together
        db.execute(files('pactlens.web').joinpath('schema.sql').read_text(encoding='utf8'))
    return pool
