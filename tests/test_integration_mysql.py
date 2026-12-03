"""Optional live-MySQL integration tests (runs when EMPLOYEE_TEST_MYSQL=1)."""

from __future__ import annotations

import os
import unittest
from decimal import Decimal

from config.settings import load_database_settings
from database.db_connection import DatabaseConnectionManager
from database.repository import EmployeeRepository
from database.user_repository import UserRepository
from models.exceptions import (
    ConcurrentModificationError,
    DuplicateEmployeeError,
    EmployeeNotFoundError,
)
from models.user import UserRole
from services.auth_service import AuthService
from services.employee_service import EmployeeService


@unittest.skipUnless(
    os.environ.get("EMPLOYEE_TEST_MYSQL") == "1",
    "Set EMPLOYEE_TEST_MYSQL=1 with a test MySQL database to run live integration tests.",
)
class MySQLIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = DatabaseConnectionManager(load_database_settings())
        with self.db.cursor(commit=True) as cur:
            cur.execute("DELETE FROM EmployeeAudit")
            cur.execute("DELETE FROM Employee")
            cur.execute("DELETE FROM AppUser")
        self.emp_service = EmployeeService(EmployeeRepository(self.db))
        self.auth_service = AuthService(UserRepository(self.db))

    def test_end_to_end_auth_optimistic_locking_soft_delete_and_audit(self) -> None:
        admin = self.auth_service.register_user("int_admin", "StrongPass123!", UserRole.ADMIN)
        created = self.emp_service.add_employee(
            101, "Integration User", "50000.00", current_user=admin
        )
        self.assertEqual(created.salary, Decimal("50000.00"))

        with self.assertRaises(DuplicateEmployeeError):
            self.emp_service.add_employee(101, "Duplicate", "1000.00", current_user=admin)

        self.emp_service.update_employee(
            101, "Updated User", "60000.00", expected_version=1, current_user=admin
        )
        with self.assertRaises(ConcurrentModificationError):
            self.emp_service.update_employee(
                101, "Stale Edit", "70000.00", expected_version=1, current_user=admin
            )

        self.emp_service.delete_employee(101, expected_version=2, current_user=admin)
        self.assertIsNone(self.emp_service.get_employee(101))
        with self.assertRaises(EmployeeNotFoundError):
            self.emp_service.delete_employee(101, current_user=admin)

        self.emp_service.restore_employee(101, current_user=admin)
        restored = self.emp_service.get_employee(101)
        self.assertIsNotNone(restored)
        assert restored is not None
        self.assertEqual(restored.version, 4)

        audits = self.emp_service.list_audit_logs(employee_id=101)
        self.assertEqual([a.action for a in audits], ["RESTORE", "DELETE", "UPDATE", "INSERT"])


if __name__ == "__main__":
    unittest.main()
