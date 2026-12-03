"""Thread-safe MySQL connection pool and exception-safe cursor context manager."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import mysql.connector
from mysql.connector import pooling

from config.settings import DatabaseSettings, load_database_settings
from models.exceptions import DatabaseError

logger = logging.getLogger("employee_mgmt.database")


class DatabaseConnectionManager:
    """Manages a lazy-initialized MySQL connection pool and safe cursor lifecycles."""

    def __init__(self, settings: DatabaseSettings | None = None) -> None:
        self._settings = settings
        self._pool: pooling.MySQLConnectionPool | None = None
        self._lock = threading.Lock()

    def _ensure_pool(self) -> pooling.MySQLConnectionPool:
        if self._pool is not None:
            return self._pool

        with self._lock:
            if self._pool is not None:
                return self._pool

            settings = self._settings or load_database_settings()
            self._settings = settings
            try:
                self._pool = pooling.MySQLConnectionPool(
                    pool_name="employee_mgmt_pool",
                    pool_size=settings.pool_size,
                    pool_reset_session=True,
                    **settings.to_connector_kwargs(),
                )
            except mysql.connector.Error as exc:
                logger.exception("Failed to initialize MySQL connection pool.")
                raise DatabaseError(
                    "Unable to initialize database connection pool. "
                    "Check DB settings and server status."
                ) from exc
            return self._pool

    def get_connection(self) -> Any:
        """Borrow a connection from the pool."""
        pool = self._ensure_pool()
        try:
            return pool.get_connection()
        except mysql.connector.Error as exc:
            logger.exception("Failed to acquire a database connection from the pool.")
            raise DatabaseError(
                "Unable to connect to the database. Verify that MySQL is running and accessible."
            ) from exc

    @contextmanager
    def cursor(self, *, commit: bool = False) -> Iterator[Any]:
        """Yield a cursor and guarantee rollback/close cleanup on all exit paths."""
        conn = None
        cur = None
        try:
            conn = self.get_connection()
            cur = conn.cursor()
            yield cur
            if commit:
                conn.commit()
        except Exception:
            if commit and conn is not None:
                try:
                    conn.rollback()
                except mysql.connector.Error:
                    logger.warning("Rollback failed after database error.", exc_info=True)
            raise
        finally:
            if cur is not None:
                try:
                    cur.close()
                except mysql.connector.Error:
                    logger.warning("Failed to close database cursor cleanly.", exc_info=True)
            if conn is not None:
                try:
                    if getattr(conn, "is_connected", lambda: True)():
                        conn.close()
                except mysql.connector.Error:
                    logger.warning("Failed to close database connection cleanly.", exc_info=True)

    def reset(self) -> None:
        """Clear the cached pool reference (primarily for testing or config reload)."""
        with self._lock:
            self._pool = None


_default_manager = DatabaseConnectionManager()


def get_default_manager() -> DatabaseConnectionManager:
    """Return the process-wide DatabaseConnectionManager."""
    return _default_manager


def get_connection() -> Any:
    """Borrow a MySQL connection using the default connection manager."""
    return _default_manager.get_connection()


@contextmanager
def get_db_cursor(*, commit: bool = False) -> Iterator[Any]:
    """Convenience context manager using the default connection manager."""
    with _default_manager.cursor(commit=commit) as cur:
        yield cur
