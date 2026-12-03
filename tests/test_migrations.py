"""Unit tests for the SQL migration runner."""

from __future__ import annotations

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock

import mysql.connector

from database.migrate import apply_migrations, split_sql_statements
from models.exceptions import DatabaseError


class FakeMigrationDB:
    def __init__(self, applied_versions: list[str], *, table_exists: bool = True) -> None:
        self.cursor_mock = MagicMock()
        self.cursor_mock.fetchone.return_value = (1 if table_exists else 0,)
        self.cursor_mock.fetchall.return_value = [(v,) for v in applied_versions]

    @contextmanager
    def cursor(self, *, commit: bool = False):
        yield self.cursor_mock


class MigrationTests(unittest.TestCase):
    def test_split_sql_statements_strips_comments_and_blanks(self) -> None:
        sql = "-- header\nCREATE TABLE A (id INT);\n\n-- next\nCREATE TABLE B (id INT);\n"
        self.assertEqual(
            split_sql_statements(sql),
            ["CREATE TABLE A (id INT)", "CREATE TABLE B (id INT)"],
        )

    def test_apply_migrations_skips_already_applied_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            mig_dir = Path(tmp_dir)
            (mig_dir / "001_init.sql").write_text("CREATE TABLE T1 (id INT);", encoding="utf-8")
            (mig_dir / "002_next.sql").write_text("CREATE TABLE T2 (id INT);", encoding="utf-8")

            db = FakeMigrationDB(["001_init.sql"], table_exists=True)
            newly_applied = apply_migrations(db, migrations_dir=mig_dir)  # type: ignore[arg-type]

        self.assertEqual(newly_applied, ["002_next.sql"])

    def test_permission_denied_1142_raises_clear_database_error(self) -> None:
        db = FakeMigrationDB([], table_exists=False)
        db.cursor_mock.execute.side_effect = [
            None,
            mysql.connector.ProgrammingError(msg="CREATE command denied", errno=1142),
        ]

        with self.assertRaises(DatabaseError) as ctx:
            apply_migrations(db)  # type: ignore[arg-type]
        self.assertIn("DDL privileges", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
