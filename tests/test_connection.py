"""Unit tests for DatabaseConnectionManager pooling and exception-safe cleanup."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import mysql.connector

from config.settings import DatabaseSettings
from database.db_connection import DatabaseConnectionManager
from models.exceptions import DatabaseError


def _sample_settings() -> DatabaseSettings:
    return DatabaseSettings(
        host="localhost",
        port=3306,
        user="employee_app",
        password="secret",
        database="employee_db",
        pool_size=3,
        connection_timeout=5,
    )


class DatabaseConnectionManagerTests(unittest.TestCase):
    def test_cursor_commits_and_closes_on_success(self) -> None:
        mock_cursor = MagicMock()
        mock_conn = MagicMock()
        mock_conn.is_connected.return_value = True
        mock_conn.cursor.return_value = mock_cursor

        mock_pool = MagicMock()
        mock_pool.get_connection.return_value = mock_conn

        manager = DatabaseConnectionManager(_sample_settings())
        with patch("database.db_connection.pooling.MySQLConnectionPool", return_value=mock_pool):
            with manager.cursor(commit=True) as cur:
                cur.execute("SELECT 1")

        mock_cursor.execute.assert_called_once_with("SELECT 1")
        mock_conn.commit.assert_called_once()
        mock_conn.rollback.assert_not_called()
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_cursor_rolls_back_and_closes_on_exception(self) -> None:
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = RuntimeError("query failed")
        mock_conn = MagicMock()
        mock_conn.is_connected.return_value = True
        mock_conn.cursor.return_value = mock_cursor

        mock_pool = MagicMock()
        mock_pool.get_connection.return_value = mock_conn

        manager = DatabaseConnectionManager(_sample_settings())
        with patch("database.db_connection.pooling.MySQLConnectionPool", return_value=mock_pool):
            with self.assertRaises(RuntimeError):
                with manager.cursor(commit=True) as cur:
                    cur.execute("DELETE FROM Employee")

        mock_conn.commit.assert_not_called()
        mock_conn.rollback.assert_called_once()
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_pool_failure_wraps_into_database_error_without_masking(self) -> None:
        manager = DatabaseConnectionManager(_sample_settings())
        with patch(
            "database.db_connection.pooling.MySQLConnectionPool",
            side_effect=mysql.connector.Error("access denied"),
        ):
            with self.assertRaises(DatabaseError):
                with manager.cursor(commit=False):
                    pass

    def test_cursor_creation_failure_still_closes_connection(self) -> None:
        mock_conn = MagicMock()
        mock_conn.is_connected.return_value = True
        mock_conn.cursor.side_effect = mysql.connector.Error("cursor error")

        mock_pool = MagicMock()
        mock_pool.get_connection.return_value = mock_conn

        manager = DatabaseConnectionManager(_sample_settings())
        with patch("database.db_connection.pooling.MySQLConnectionPool", return_value=mock_pool):
            with self.assertRaises(mysql.connector.Error):
                with manager.cursor(commit=True):
                    pass

        mock_conn.rollback.assert_called_once()
        mock_conn.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
