"""Unit tests for EmployeeService validation, RBAC, soft-delete restore, pagination, and CSV."""

from __future__ import annotations

import csv
import importlib
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

from models.employee import Employee
from models.exceptions import AuthorizationError, ValidationError
from models.user import AppUser, UserRole
from services.employee_service import (
    EmployeeService,
    validate_employee_id,
    validate_employee_name,
    validate_employee_salary,
)


class ValidationTests(unittest.TestCase):
    def test_valid_inputs_are_normalized(self) -> None:
        self.assertEqual(validate_employee_id(" 42 "), 42)
        self.assertEqual(validate_employee_name("  Jane Doe  "), "Jane Doe")
        self.assertEqual(validate_employee_salary("50000.5"), Decimal("50000.50"))
        self.assertEqual(validate_employee_salary(0), Decimal("0.00"))

    def test_invalid_employee_ids_are_rejected(self) -> None:
        for bad_id in ["", "   ", "0", "-5", "abc", "1.5", True, 2_147_483_648]:
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValidationError):
                    validate_employee_id(bad_id)  # type: ignore[arg-type]

    def test_invalid_names_are_rejected(self) -> None:
        for bad_name in ["", "   ", "x" * 101]:
            with self.subTest(bad_name=bad_name):
                with self.assertRaises(ValidationError):
                    validate_employee_name(bad_name)

    def test_invalid_salaries_are_rejected(self) -> None:
        for bad_salary in ["", "-0.01", "NaN", "Infinity", "12.345", "100000000.00", "abc", True]:
            with self.subTest(bad_salary=bad_salary):
                with self.assertRaises(ValidationError):
                    validate_employee_salary(bad_salary)  # type: ignore[arg-type]


class EmployeeServiceTests(unittest.TestCase):
    def test_add_employee_delegates_normalized_model_and_actor(self) -> None:
        repo = MagicMock()
        service = EmployeeService(repository=repo)
        editor = AppUser(id=1, username="editor1", role=UserRole.EDITOR)

        emp = service.add_employee(" 7 ", " Alice Smith ", "65432.1", current_user=editor)

        expected = Employee(id=7, name="Alice Smith", salary=Decimal("65432.10"))
        self.assertEqual(emp, expected)
        repo.add.assert_called_once_with(expected, actor_username="editor1")

    def test_viewer_role_cannot_add_update_delete_or_restore(self) -> None:
        repo = MagicMock()
        service = EmployeeService(repository=repo)
        viewer = AppUser(id=2, username="viewer1", role=UserRole.VIEWER)

        with self.assertRaises(AuthorizationError):
            service.add_employee(1, "Alice", "1000", current_user=viewer)
        with self.assertRaises(AuthorizationError):
            service.update_employee(1, "Alice", "1000", current_user=viewer)
        with self.assertRaises(AuthorizationError):
            service.delete_employee(1, current_user=viewer)
        with self.assertRaises(AuthorizationError):
            service.restore_employee(1, current_user=viewer)
        repo.add.assert_not_called()
        repo.update.assert_not_called()
        repo.delete.assert_not_called()
        repo.restore.assert_not_called()

    def test_restore_employee_delegates_actor(self) -> None:
        repo = MagicMock()
        service = EmployeeService(repository=repo)
        editor = AppUser(id=1, username="editor1", role=UserRole.EDITOR)

        restored_id = service.restore_employee("12", current_user=editor)
        self.assertEqual(restored_id, 12)
        repo.restore.assert_called_once_with(12, actor_username="editor1")

    def test_validation_blocks_repository_call_on_bad_input(self) -> None:
        repo = MagicMock()
        service = EmployeeService(repository=repo)

        with self.assertRaises(ValidationError):
            service.add_employee("-1", "Alice", "1000")
        repo.add.assert_not_called()

    def test_list_employees_page_clamps_page_and_computes_totals(self) -> None:
        repo = MagicMock()
        repo.count_all.return_value = 30
        repo.list_all.return_value = [Employee(id=26, name="Zed", salary=Decimal("40000.00"))]
        service = EmployeeService(repository=repo)

        page_data = service.list_employees_page(page=99, page_size=25)

        self.assertEqual(page_data.total_count, 30)
        self.assertEqual(page_data.total_pages, 2)
        self.assertEqual(page_data.page, 2)
        repo.list_all.assert_called_once_with(
            search=None, sort_by="id", sort_dir="asc", limit=25, offset=25
        )

    def test_export_employees_csv_neutralizes_formula_injection(self) -> None:
        repo = MagicMock()
        repo.list_all.side_effect = [
            [
                Employee(id=1, name="=CMD()", salary=Decimal("1000.00"), version=2),
                Employee(id=2, name="Alice", salary=Decimal("2500.50"), version=1),
            ]
        ]
        service = EmployeeService(repository=repo)

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "employees.csv"
            count = service.export_employees_csv(csv_path)
            with csv_path.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.reader(handle))

        self.assertEqual(count, 2)
        self.assertEqual(rows[0], ["Id", "Name", "Salary", "Version", "UpdatedAt"])
        self.assertEqual(rows[1][:4], ["1", "'=CMD()", "1000.00", "2"])
        self.assertEqual(rows[2][:4], ["2", "Alice", "2500.50", "1"])

    def test_importing_ui_menu_has_no_window_side_effects(self) -> None:
        module = importlib.import_module("ui.menu")
        self.assertTrue(callable(module.run_menu))


if __name__ == "__main__":
    unittest.main()
