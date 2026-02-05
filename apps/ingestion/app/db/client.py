from contextlib import contextmanager

import psycopg

from app.config import get_settings


class Database:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._conn: psycopg.Connection | None = None

    def connect(self) -> None:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(self._settings.database_url)
            self._conn.autocommit = False

    def close(self) -> None:
        if self._conn is not None and not self._conn.closed:
            self._conn.close()

    @contextmanager
    def cursor(self):
        self.connect()
        assert self._conn is not None
        with self._conn.cursor() as cur:
            try:
                yield cur
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise


db = Database()
