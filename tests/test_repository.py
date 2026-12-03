"""Unit tests for EmployeeRepository with mocked database cursors."""

from __future__ import annotations

import unittest
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock

import mysql.connector

from database.repository import EmployeeRepository
from models.employee import Employee
from models.exceptions import (
    ConcurrentModificationError,
    DuplicateEmployeeError,
    EmployeeNotFoundError,
    ValidationError,
)


class FakeConnectionManager:
    def __init__(self, cursor: MagicMock) -> None:
        self._cursor = cursor
        self.commit_flags: list[bool] = []

    @contextmanager
    def cursor(self, *, commit: bool = False):
        self.commit_flags.append(commit)
        yield self._cursor


class EmployeeRepositoryTests(unittest.TestCase):
    def test_add_inserts_employee_and_audit_record(self) -> None:
        cur = MagicMock()
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.add(Employee(id=10, name="Alice", salary=Decimal("50000.00")), actor_username="admin1")

        self.assertEqual(cur.execute.call_count, 2)
        first_sql, first_params = cur.execute.call_args_list[0][0]
        second_sql, second_params = cur.execute.call_args_list[1][0]
        self.assertIn("INSERT INTO Employee", first_sql)
        self.assertEqual(first_params, (10, "Alice", Decimal("50000.00")))
        self.assertIn("INSERT INTO EmployeeAudit", second_sql)
        self.assertEqual(second_params, (10, "admin1", "Alice", Decimal("50000.00")))

    def test_add_duplicate_id_raises_duplicate_employee_error(self) -> None:
        cur = MagicMock()
        cur.execute.side_effect = mysql.connector.IntegrityError(
            msg="Duplicate entry '10' for key 'PRIMARY'", errno=1062
        )
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(DuplicateEmployeeError):
            repo.add(Employee(id=10, name="Alice", salary=Decimal("50000.00")))

    def test_add_check_constraint_raises_validation_error(self) -> None:
        cur = MagicMock()
        cur.execute.side_effect = mysql.connector.DatabaseError(
            msg="Check constraint violated", errno=3819
        )
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(ValidationError):
            repo.add(Employee(id=10, name="Alice", salary=Decimal("50000.00")))

    def test_update_missing_row_raises_employee_not_found(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = None
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(EmployeeNotFoundError):
            repo.update(Employee(id=999, name="Ghost", salary=Decimal("1000.00")))

    def test_update_stale_version_raises_concurrent_modification(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 3)
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(ConcurrentModificationError):
            repo.update(
                Employee(id=10, name="Alice New", salary=Decimal("55000.00")),
                expected_version=2,
            )

    def test_update_success_increments_version_and_writes_audit(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 2)
        cur.rowcount = 1
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.update(
            Employee(id=10, name="Alice Updated", salary=Decimal("60000.00")),
            actor_username="hr_editor",
            expected_version=2,
        )

        self.assertEqual(cur.execute.call_count, 3)
        update_sql, update_params = cur.execute.call_args_list[1][0]
        audit_sql, audit_params = cur.execute.call_args_list[2][0]
        self.assertIn(
            "Version = Version + 1 WHERE Id = %s AND Version = %s AND DeletedAt IS NULL",
            update_sql,
        )
        self.assertEqual(update_params, ("Alice Updated", Decimal("60000.00"), 10, 2))
        self.assertIn("INSERT INTO EmployeeAudit", audit_sql)
        self.assertEqual(
            audit_params,
            (10, "hr_editor", "Alice", Decimal("50000.00"), "Alice Updated", Decimal("60000.00")),
        )

    def test_delete_performs_soft_delete_and_writes_audit(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 2)
        cur.rowcount = 1
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.delete(10, actor_username="admin1", expected_version=2)

        delete_sql, delete_params = cur.execute.call_args_list[1][0]
        audit_sql, audit_params = cur.execute.call_args_list[2][0]
        self.assertIn("SET DeletedAt = CURRENT_TIMESTAMP, Version = Version + 1", delete_sql)
        self.assertEqual(delete_params, (10, 2))
        self.assertIn("'DELETE'", audit_sql)
        self.assertEqual(audit_params, (10, "admin1", "Alice", Decimal("50000.00")))

    def test_delete_missing_row_raises_employee_not_found(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = None
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(EmployeeNotFoundError):
            repo.delete(999)

    def test_delete_stale_version_raises_concurrent_modification(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 4)
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(ConcurrentModificationError):
            repo.delete(10, expected_version=3)

    def test_restore_clears_deleted_at_and_writes_restore_audit(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 3, datetime(2026, 1, 1))
        cur.rowcount = 1
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.restore(10, actor_username="admin1")

        restore_sql, restore_params = cur.execute.call_args_list[1][0]
        audit_sql, audit_params = cur.execute.call_args_list[2][0]
        self.assertIn("SET DeletedAt = NULL, Version = Version + 1", restore_sql)
        self.assertEqual(restore_params, (10, 3))
        self.assertIn("'RESTORE'", audit_sql)
        self.assertEqual(audit_params, (10, "admin1", "Alice", Decimal("50000.00")))

    def test_restore_active_employee_raises_validation_error(self) -> None:
        cur = MagicMock()
        cur.fetchone.return_value = (10, "Alice", Decimal("50000.00"), 1, None)
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(ValidationError):
            repo.restore(10)

    def test_list_all_filters_deleted_and_uses_allowlisted_sort(self) -> None:
        cur = MagicMock()
        cur.fetchall.return_value = [
            (1, "Alice", Decimal("75000.00"), 1, None, None, None),
            (2, "Bob", Decimal("62000.50"), 2, None, None, None),
        ]
        db = FakeConnectionManager(cur)
        repo = EmployeeRepository(db)

        results = repo.list_all(sort_by="salary", sort_dir="desc", limit=50, offset=0)

        self.assertEqual(db.commit_flags, [False])
        sql, params = cur.execute.call_args[0]
        self.assertIn(
            "SELECT Id, Name, Salary, Version, CreatedAt, UpdatedAt, DeletedAt FROM Employee",
            sql,
        )
        self.assertIn("WHERE DeletedAt IS NULL", sql)
        self.assertIn("ORDER BY Salary DESC, Id ASC LIMIT %s OFFSET %s", sql)
        self.assertEqual(params, (50, 0))
        self.assertEqual(len(results), 2)

    def test_list_all_rejects_unknown_sort_column(self) -> None:
        cur = MagicMock()
        repo = EmployeeRepository(FakeConnectionManager(cur))

        with self.assertRaises(ValidationError):
            repo.list_all(sort_by="Id; DROP TABLE Employee")

    def test_list_all_escapes_like_wildcards_for_text_search(self) -> None:
        cur = MagicMock()
        cur.fetchall.return_value = []
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.list_all(search="100%_dev")

        sql, params = cur.execute.call_args[0]
        self.assertIn("DeletedAt IS NULL AND Name LIKE %s ESCAPE", sql)
        self.assertEqual(params[0], "%100\\%\\_dev%")

    def test_list_all_numeric_search_matches_id_or_name(self) -> None:
        cur = MagicMock()
        cur.fetchall.return_value = []
        repo = EmployeeRepository(FakeConnectionManager(cur))

        repo.list_all(search="42")

        sql, params = cur.execute.call_args[0]
        self.assertIn("DeletedAt IS NULL AND (Id = %s OR Name LIKE %s", sql)
        self.assertEqual(params[:2], (42, "%42%"))


if __name__ == "__main__":
    unittest.main()
