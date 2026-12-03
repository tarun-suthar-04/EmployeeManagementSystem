"""Repository layer encapsulating SQL queries, optimistic locking, and audit trails."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

import mysql.connector

from database.db_connection import DatabaseConnectionManager, get_default_manager
from models.audit import EmployeeAuditEntry
from models.employee import Employee
from models.exceptions import (
    ConcurrentModificationError,
    DatabaseError,
    DuplicateEmployeeError,
    EmployeeNotFoundError,
    ValidationError,
)

logger = logging.getLogger("employee_mgmt.repository")

_MYSQL_ERR_DUPLICATE_ENTRY = 1062
_MYSQL_ERR_CHECK_CONSTRAINT = 3819

_SORT_COLUMN_MAP = {
    "id": "Id",
    "name": "Name",
    "salary": "Salary",
    "updated_at": "UpdatedAt",
}
_SORT_DIRECTION_MAP = {
    "asc": "ASC",
    "desc": "DESC",
}


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_employee(row: tuple[Any, ...]) -> Employee:
    if len(row) >= 6:
        return Employee(
            id=int(row[0]),
            name=str(row[1]),
            salary=Decimal(str(row[2])),
            version=int(row[3]),
            created_at=row[4],
            updated_at=row[5],
        )
    return Employee(
        id=int(row[0]),
        name=str(row[1]),
        salary=Decimal(str(row[2])),
    )


def _build_search_clause(search: str | None) -> tuple[str, tuple[Any, ...]]:
    term = (search or "").strip()
    if not term:
        return "", ()

    like_pattern = f"%{_escape_like(term)}%"
    if term.isdigit():
        return "WHERE Id = %s OR Name LIKE %s ESCAPE '\\\\'", (int(term), like_pattern)
    return "WHERE Name LIKE %s ESCAPE '\\\\'", (like_pattern,)


class EmployeeRepository:
    """Data-access object for Employee CRUD, optimistic locking, and audit logging."""

    def __init__(self, connection_manager: DatabaseConnectionManager | None = None) -> None:
        self._db = connection_manager or get_default_manager()

    def add(self, employee: Employee, *, actor_username: str = "system") -> None:
        """Insert a new employee record and write an INSERT audit entry."""
        insert_emp = "INSERT INTO Employee (Id, Name, Salary, Version) VALUES (%s, %s, %s, 1)"
        insert_audit = (
            "INSERT INTO EmployeeAudit "
            "(EmployeeId, Action, ActorUsername, OldName, OldSalary, NewName, NewSalary) "
            "VALUES (%s, 'INSERT', %s, NULL, NULL, %s, %s)"
        )
        try:
            with self._db.cursor(commit=True) as cur:
                cur.execute(insert_emp, (employee.id, employee.name, employee.salary))
                cur.execute(
                    insert_audit,
                    (employee.id, actor_username, employee.name, employee.salary),
                )
        except mysql.connector.IntegrityError as exc:
            if getattr(exc, "errno", None) == _MYSQL_ERR_DUPLICATE_ENTRY:
                logger.info("Duplicate employee insert attempted for ID %s.", employee.id)
                raise DuplicateEmployeeError(f"Employee ID {employee.id} already exists.") from exc
            logger.exception("Integrity error inserting employee ID %s.", employee.id)
            raise DatabaseError("Unable to add employee due to a database integrity error.") from exc
        except mysql.connector.Error as exc:
            if getattr(exc, "errno", None) == _MYSQL_ERR_CHECK_CONSTRAINT:
                raise ValidationError("Employee data failed database validation constraints.") from exc
            logger.exception("Database error inserting employee ID %s.", employee.id)
            raise DatabaseError("Unable to add employee due to a database error.") from exc

    def update(
        self,
        employee: Employee,
        *,
        actor_username: str = "system",
        expected_version: int | None = None,
    ) -> None:
        """Update an employee using optimistic locking and write an UPDATE audit entry."""
        select_for_update = "SELECT Id, Name, Salary, Version FROM Employee WHERE Id = %s FOR UPDATE"
        update_sql = (
            "UPDATE Employee SET Name = %s, Salary = %s, Version = Version + 1 "
            "WHERE Id = %s AND Version = %s"
        )
        insert_audit = (
            "INSERT INTO EmployeeAudit "
            "(EmployeeId, Action, ActorUsername, OldName, OldSalary, NewName, NewSalary) "
            "VALUES (%s, 'UPDATE', %s, %s, %s, %s, %s)"
        )
        try:
            with self._db.cursor(commit=True) as cur:
                cur.execute(select_for_update, (employee.id,))
                existing = cur.fetchone()
                if existing is None:
                    raise EmployeeNotFoundError(f"Employee ID {employee.id} was not found.")

                old_name = str(existing[1])
                old_salary = Decimal(str(existing[2]))
                current_version = int(existing[3])

                if expected_version is not None and current_version != expected_version:
                    raise ConcurrentModificationError(
                        f"Employee ID {employee.id} was modified by another user. "
                        "Refresh the table and try again."
                    )

                cur.execute(
                    update_sql,
                    (employee.name, employee.salary, employee.id, current_version),
                )
                if cur.rowcount == 0:
                    raise ConcurrentModificationError(
                        f"Employee ID {employee.id} was modified concurrently."
                    )

                cur.execute(
                    insert_audit,
                    (
                        employee.id,
                        actor_username,
                        old_name,
                        old_salary,
                        employee.name,
                        employee.salary,
                    ),
                )
        except (EmployeeNotFoundError, ConcurrentModificationError):
            raise
        except mysql.connector.Error as exc:
            if getattr(exc, "errno", None) == _MYSQL_ERR_CHECK_CONSTRAINT:
                raise ValidationError("Employee data failed database validation constraints.") from exc
            logger.exception("Database error updating employee ID %s.", employee.id)
            raise DatabaseError("Unable to update employee due to a database error.") from exc

    def delete(
        self,
        employee_id: int,
        *,
        actor_username: str = "system",
        expected_version: int | None = None,
    ) -> None:
        """Delete an employee with optional version check and write a DELETE audit entry."""
        select_for_update = "SELECT Id, Name, Salary, Version FROM Employee WHERE Id = %s FOR UPDATE"
        delete_sql = "DELETE FROM Employee WHERE Id = %s AND Version = %s"
        insert_audit = (
            "INSERT INTO EmployeeAudit "
            "(EmployeeId, Action, ActorUsername, OldName, OldSalary, NewName, NewSalary) "
            "VALUES (%s, 'DELETE', %s, %s, %s, NULL, NULL)"
        )
        try:
            with self._db.cursor(commit=True) as cur:
                cur.execute(select_for_update, (employee_id,))
                existing = cur.fetchone()
                if existing is None:
                    raise EmployeeNotFoundError(f"Employee ID {employee_id} was not found.")

                old_name = str(existing[1])
                old_salary = Decimal(str(existing[2]))
                current_version = int(existing[3])

                if expected_version is not None and current_version != expected_version:
                    raise ConcurrentModificationError(
                        f"Employee ID {employee_id} was modified by another user. "
                        "Refresh the table before deleting."
                    )

                cur.execute(delete_sql, (employee_id, current_version))
                if cur.rowcount == 0:
                    raise ConcurrentModificationError(
                        f"Employee ID {employee_id} was modified concurrently."
                    )

                cur.execute(insert_audit, (employee_id, actor_username, old_name, old_salary))
        except (EmployeeNotFoundError, ConcurrentModificationError):
            raise
        except mysql.connector.Error as exc:
            logger.exception("Database error deleting employee ID %s.", employee_id)
            raise DatabaseError("Unable to delete employee due to a database error.") from exc

    def get_by_id(self, employee_id: int) -> Employee | None:
        """Fetch a single employee by ID, or None if not found."""
        query = (
            "SELECT Id, Name, Salary, Version, CreatedAt, UpdatedAt "
            "FROM Employee WHERE Id = %s"
        )
        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute(query, (employee_id,))
                row = cur.fetchone()
                return _row_to_employee(row) if row is not None else None
        except mysql.connector.Error as exc:
            logger.exception("Database error fetching employee ID %s.", employee_id)
            raise DatabaseError("Unable to retrieve employee record.") from exc

    def count_all(self, *, search: str | None = None) -> int:
        """Return total employee records matching the optional search term."""
        where_clause, where_params = _build_search_clause(search)
        query = f"SELECT COUNT(*) FROM Employee {where_clause}".strip()
        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute(query, where_params)
                row = cur.fetchone()
                return int(row[0]) if row is not None else 0
        except mysql.connector.Error as exc:
            logger.exception("Database error counting employees.")
            raise DatabaseError("Unable to count employee records.") from exc

    def list_all(
        self,
        *,
        search: str | None = None,
        sort_by: str = "id",
        sort_dir: str = "asc",
        limit: int = 500,
        offset: int = 0,
    ) -> list[Employee]:
        """Fetch employees with allowlisted sorting, search filter, and pagination."""
        if limit <= 0 or offset < 0:
            raise ValidationError("Pagination limit must be positive and offset non-negative.")

        column_sql = _SORT_COLUMN_MAP.get(sort_by.lower())
        direction_sql = _SORT_DIRECTION_MAP.get(sort_dir.lower())
        if column_sql is None or direction_sql is None:
            raise ValidationError("Unsupported sort column or direction.")

        where_clause, where_params = _build_search_clause(search)
        order_clause = (
            f"ORDER BY {column_sql} {direction_sql}, Id ASC"
            if column_sql != "Id"
            else f"ORDER BY Id {direction_sql}"
        )
        query = (
            "SELECT Id, Name, Salary, Version, CreatedAt, UpdatedAt FROM Employee "
            f"{where_clause} {order_clause} LIMIT %s OFFSET %s"
        )
        params = (*where_params, limit, offset)

        try:
            with self._db.cursor(commit=False) as cur:
                cur.execute(query, params)
                rows = cur.fetchall()
                return [_row_to_employee(row) for row in rows]
        except mysql.connector.Error as exc:
            logger.exception("Database error listing employees.")
            raise DatabaseError("Unable to load employee records.") from exc

    def list_audit_logs(
        self,
        *,
        employee_id: int | None = None,
        limit: int = 100,
    ) -> list[EmployeeAuditEntry]:
        """Return recent audit entries, optionally filtered by employee ID."""
        if limit <= 0:
            raise ValidationError("Audit log limit must be positive.")

        try:
            with self._db.cursor(commit=False) as cur:
                if employee_id is not None:
                    query = (
                        "SELECT AuditId, EmployeeId, Action, ActorUsername, "
                        "OldName, OldSalary, NewName, NewSalary, ChangedAt "
                        "FROM EmployeeAudit WHERE EmployeeId = %s "
                        "ORDER BY AuditId DESC LIMIT %s"
                    )
                    cur.execute(query, (employee_id, limit))
                else:
                    query = (
                        "SELECT AuditId, EmployeeId, Action, ActorUsername, "
                        "OldName, OldSalary, NewName, NewSalary, ChangedAt "
                        "FROM EmployeeAudit ORDER BY AuditId DESC LIMIT %s"
                    )
                    cur.execute(query, (limit,))

                rows = cur.fetchall()
                return [
                    EmployeeAuditEntry(
                        audit_id=int(row[0]),
                        employee_id=int(row[1]),
                        action=str(row[2]),
                        actor_username=str(row[3]),
                        old_name=str(row[4]) if row[4] is not None else None,
                        old_salary=Decimal(str(row[5])) if row[5] is not None else None,
                        new_name=str(row[6]) if row[6] is not None else None,
                        new_salary=Decimal(str(row[7])) if row[7] is not None else None,
                        changed_at=row[8],
                    )
                    for row in rows
                ]
        except mysql.connector.Error as exc:
            logger.exception("Database error reading employee audit logs.")
            raise DatabaseError("Unable to load audit history.") from exc
