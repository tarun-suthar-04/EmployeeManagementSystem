"""Backward-compatible database facade and legacy module entry point."""

from __future__ import annotations

from decimal import Decimal

from services.employee_service import EmployeeService

_service = EmployeeService()


def AddEmployee(Id: int | str, Name: str, Salary: int | float | str | Decimal) -> None:
    """Validate and insert an employee record (legacy PascalCase wrapper)."""
    _service.add_employee(Id, Name, Salary)


def UpdateEmployee(Id: int | str, Name: str, Salary: int | float | str | Decimal) -> None:
    """Validate and update an existing employee record (legacy PascalCase wrapper)."""
    _service.update_employee(Id, Name, Salary)


def DeleteEmployee(Id: int | str) -> None:
    """Validate and delete an employee record (legacy PascalCase wrapper)."""
    _service.delete_employee(Id)


def FetchRecords() -> list[tuple[int, str, Decimal]]:
    """Return all employee records as tuples (legacy PascalCase wrapper)."""
    return [(emp.id, emp.name, emp.salary) for emp in _service.list_employees()]


if __name__ == "__main__":
    from ui.menu import run_menu

    run_menu()
