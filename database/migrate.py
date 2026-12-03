"""Idempotent SQL migration runner tracked via SchemaMigrations."""

from __future__ import annotations

import logging
import os
from dataclasses import replace
from pathlib import Path

import mysql.connector

from config.logging_config import configure_logging
from config.settings import load_database_settings
from database.db_connection import DatabaseConnectionManager, get_default_manager
from models.exceptions import DatabaseError

logger = logging.getLogger("employee_mgmt.migrate")

_DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def split_sql_statements(sql_text: str) -> list[str]:
    """Split SQL script text into executable statements, stripping '--' line comments."""
    cleaned_lines = [
        line for line in sql_text.splitlines() if not line.lstrip().startswith("--")
    ]
    cleaned = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


def build_migration_manager() -> DatabaseConnectionManager:
    """Use optional EMPLOYEE_MIGRATION_DB_USER/PASSWORD overrides when running DDL."""
    base_settings = load_database_settings()
    mig_user = os.environ.get("EMPLOYEE_MIGRATION_DB_USER", "").strip()
    mig_password = os.environ.get("EMPLOYEE_MIGRATION_DB_PASSWORD", "")
    if mig_user:
        settings = replace(
            base_settings,
            user=mig_user,
            password=mig_password or base_settings.password,
        )
        return DatabaseConnectionManager(settings)
    return get_default_manager()


def apply_migrations(
    connection_manager: DatabaseConnectionManager | None = None,
    migrations_dir: Path | None = None,
) -> list[str]:
    """Apply pending *.sql migrations in lexical order and return applied filenames."""
    db = connection_manager or build_migration_manager()
    target_dir = migrations_dir or _DEFAULT_MIGRATIONS_DIR
    if not target_dir.is_dir():
        return []

    sql_files = sorted(target_dir.glob("*.sql"))
    applied_now: list[str] = []

    try:
        with db.cursor(commit=True) as cur:
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = DATABASE() AND table_name = 'SchemaMigrations'"
            )
            exists_row = cur.fetchone()
            if not exists_row or int(exists_row[0]) == 0:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS SchemaMigrations (
                      Version VARCHAR(50) NOT NULL,
                      AppliedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                      PRIMARY KEY (Version)
                    ) ENGINE = InnoDB
                    """
                )
            cur.execute("SELECT Version FROM SchemaMigrations")
            already_applied = {str(row[0]) for row in cur.fetchall()}

        for sql_file in sql_files:
            version = sql_file.name
            if version in already_applied:
                continue

            statements = split_sql_statements(sql_file.read_text(encoding="utf-8"))
            with db.cursor(commit=True) as cur:
                for statement in statements:
                    cur.execute(statement)
                cur.execute("INSERT INTO SchemaMigrations (Version) VALUES (%s)", (version,))
            logger.info("Applied migration %s", version)
            applied_now.append(version)
    except mysql.connector.Error as exc:
        if getattr(exc, "errno", None) == 1142:
            raise DatabaseError(
                "Database account lacks DDL privileges (CREATE/ALTER) for migrations. "
                "Run migrations using an admin account via EMPLOYEE_MIGRATION_DB_USER/"
                "EMPLOYEE_MIGRATION_DB_PASSWORD, or apply schema.sql as root."
            ) from exc
        raise DatabaseError(f"Migration failed: {exc.msg}") from exc

    return applied_now


if __name__ == "__main__":
    configure_logging()
    applied = apply_migrations()
    print(f"Applied migrations: {applied or 'none (up to date)'}")
