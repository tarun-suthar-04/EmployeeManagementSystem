"""Repository for application user accounts and RBAC roles."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import mysql.connector

from database.db_connection import DatabaseConnectionManager, get_default_manager
from models.exceptions import DatabaseError, DuplicateUserError
from models.user import AppUser, UserRole

logger = logging.getLogger("employee_mgmt.user_repository")

_MYSQL_ERR_DUPLICATE_ENTRY = 1062


@dataclass(frozen=True, slots=True)
class StoredUserRecord:
    """Internal authentication record including password hash."""

    user: AppUser
    password_hash: str


def _row_to_user(row: tuple[Any, ...]) -> AppUser:
    return AppUser(
        id=int(row[0]),
        username=str(row[1]),
        role=UserRole(str(row[2])),
        is_active=bool(row[3]),
        created_at=row[4] if len(row) > 4 else None,
    )


class UserRepository:
    """Data-access object for AppUser accounts."""

    def __init__(self, connection_manager: DatabaseConnectionManager | None = None) -> None:
        self._db = connection_manager or get_default_manager()

    def create_user(self, username: str, password_hash: str, role: UserRole) -> AppUser:
        """Insert a new application user and return the public AppUser model."""
        insert_sql = (
            "INSERT INTO AppUser (Username, PasswordHash, Role, IsActive) "
            "VALUES (%s, %s, %s, TRUE)"
        )
        select_sql = "SELECT Id, Username, Role, IsActive, CreatedAt FROM AppUser WHERE Username = %s"
        try:
            with self._db.cursor(commit=True) as cur:
                cur.execute(insert_sql, (username, password_hash, role.value))
                cur.execute(select_sql, (username,))
                row = cur.fetchone()
                if row is None:
                    raise DatabaseError("User creation did not return a persisted record.")
                return _row_to_user(row)
        except mysql.connector.IntegrityError as exc:
            if getattr(exc, "errno", None) == _MYSQL_ERR_DUPLICATE_ENTRY:
                raise DuplicateUserError(f"Username '{username}' already exists.") from exc
            logger.exception("Integrity error creating user '%s'.", username)
            raise DatabaseError("Unable to create user account.") from exc
        except mysql.connector.Error as exc:
            logger.exception("Database error creating user '%s'.", username)
            raise DatabaseError("Unable to create user account.") from exc

    def get_by_username(self, username: str) -> StoredUserRecord | None:
        """Fetch user account and stored password hash by username."""
        query = (
            "SELECT Id, Username, Role, IsActive, CreatedAt, PasswordHash "
            "FROM AppUser WHERE Username = %s"
        )
        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute(query, (username,))
                row = cur.fetchone()
                if row is None:
                    return None
                user = _row_to_user(row[:5])
                return StoredUserRecord(user=user, password_hash=str(row[5]))
        except mysql.connector.Error as exc:
            logger.exception("Database error fetching user '%s'.", username)
            raise DatabaseError("Unable to verify user credentials.") from exc

    def count_users(self) -> int:
        """Return total number of registered application users."""
        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute("SELECT COUNT(*) FROM AppUser")
                row = cur.fetchone()
                return int(row[0]) if row is not None else 0
        except mysql.connector.Error as exc:
            logger.exception("Database error counting users.")
            raise DatabaseError("Unable to count application users.") from exc

    def list_users(self) -> list[AppUser]:
        """List all registered application users ordered by username."""
        query = "SELECT Id, Username, Role, IsActive, CreatedAt FROM AppUser ORDER BY Username ASC"
        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute(query)
                return [_row_to_user(row) for row in cur.fetchall()]
        except mysql.connector.Error as exc:
            logger.exception("Database error listing users.")
            raise DatabaseError("Unable to list application users.") from exc
