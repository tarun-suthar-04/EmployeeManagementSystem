"""Business validation, RBAC enforcement, soft-delete restore, pagination, and CSV export."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from database.repository import EmployeeRepository
from models.audit import EmployeeAuditEntry
from models.employee import Employee
from models.exceptions import AuthorizationError, ValidationError
from models.user import AppUser

_MAX_INT32 = 2_147_483_647
_MAX_NAME_LENGTH = 100
_MIN_SALARY = Decimal("0.00")
_MAX_SALARY = Decimal("99999999.99")
_SALARY_QUANTUM = Decimal("0.01")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True, slots=True)
class EmployeePage:
    """Paginated slice of active employee records."""

    items: list[Employee]
    total_count: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        if self.total_count == 0:
            return 1
        return math.ceil(self.total_count / self.page_size)


def _sanitize_csv_cell(value: str) -> str:
    """Neutralize spreadsheet formula injection characters in exported text."""
    if value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def validate_employee_id(raw_id: int | str) -> int:
    """Validate and parse a positive 32-bit integer employee ID."""
    if isinstance(raw_id, bool):
        raise ValidationError("Employee ID must be a positive whole number.")

    if isinstance(raw_id, int):
        employee_id = raw_id
    elif isinstance(raw_id, str):
        stripped = raw_id.strip()
        if not stripped:
            raise ValidationError("Employee ID is required.")
        try:
            employee_id = int(stripped)
        except ValueError as exc:
            raise ValidationError("Employee ID must be a positive whole number.") from exc
    else:
        raise ValidationError("Employee ID must be a positive whole number.")

    if employee_id <= 0 or employee_id > _MAX_INT32:
        raise ValidationError(f"Employee ID must be between 1 and {_MAX_INT32}.")
    return employee_id


def validate_employee_name(raw_name: str) -> str:
    """Validate and normalize an employee name."""
    if not isinstance(raw_name, str):
        raise ValidationError("Employee name must be text.")
    name = raw_name.strip()
    if not name:
        raise ValidationError("Employee name cannot be blank.")
    if len(name) > _MAX_NAME_LENGTH:
        raise ValidationError(f"Employee name cannot exceed {_MAX_NAME_LENGTH} characters.")
    return name


def validate_employee_salary(raw_salary: int | float | str | Decimal) -> Decimal:
    """Validate and normalize salary as a finite DECIMAL(10, 2) value."""
    if isinstance(raw_salary, bool) or raw_salary is None:
        raise ValidationError("Salary must be a valid non-negative number.")

    raw_text = raw_salary.strip() if isinstance(raw_salary, str) else str(raw_salary).strip()
    if not raw_text:
        raise ValidationError("Salary is required.")

    try:
        salary = Decimal(raw_text)
    except InvalidOperation as exc:
        raise ValidationError("Salary must be a valid number (e.g., 50000.00).") from exc

    if not salary.is_finite():
        raise ValidationError("Salary must be a finite number.")
    if salary < _MIN_SALARY or salary > _MAX_SALARY:
        raise ValidationError(f"Salary must be between {_MIN_SALARY} and {_MAX_SALARY}.")

    exponent = salary.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValidationError("Salary can have at most 2 decimal places.")

    return salary.quantize(_SALARY_QUANTUM)


def build_employee(
    raw_id: int | str,
    raw_name: str,
    raw_salary: int | float | str | Decimal,
    *,
    version: int = 1,
) -> Employee:
    """Validate raw inputs and return a normalized Employee instance."""
    return Employee(
        id=validate_employee_id(raw_id),
        name=validate_employee_name(raw_name),
        salary=validate_employee_salary(raw_salary),
        version=version,
    )


def _require_write_permission(current_user: AppUser | None) -> str:
    if current_user is None:
        return "system"
    if not current_user.role.can_write:
        raise AuthorizationError(
            f"User '{current_user.username}' ({current_user.role.value}) "
            "does not have permission to modify employee records."
        )
    return current_user.username


class EmployeeService:
    """Coordinates validation, RBAC authorization, and repository persistence."""

    def __init__(self, repository: EmployeeRepository | None = None) -> None:
        self._repository = repository or EmployeeRepository()

    def add_employee(
        self,
        raw_id: int | str,
        raw_name: str,
        raw_salary: int | float | str | Decimal,
        *,
        current_user: AppUser | None = None,
    ) -> Employee:
        """Validate input, authorize, and persist a new employee."""
        actor = _require_write_permission(current_user)
        employee = build_employee(raw_id, raw_name, raw_salary)
        self._repository.add(employee, actor_username=actor)
        return employee

    def update_employee(
        self,
        raw_id: int | str,
        raw_name: str,
        raw_salary: int | float | str | Decimal,
        *,
        expected_version: int | None = None,
        current_user: AppUser | None = None,
    ) -> Employee:
        """Validate input, authorize, and update an existing employee."""
        actor = _require_write_permission(current_user)
        employee = build_employee(raw_id, raw_name, raw_salary)
        self._repository.update(
            employee,
            actor_username=actor,
            expected_version=expected_version,
        )
        return employee

    def delete_employee(
        self,
        raw_id: int | str,
        *,
        expected_version: int | None = None,
        current_user: AppUser | None = None,
    ) -> int:
        """Validate ID, authorize, and soft-delete an existing employee."""
        actor = _require_write_permission(current_user)
        employee_id = validate_employee_id(raw_id)
        self._repository.delete(
            employee_id,
            actor_username=actor,
            expected_version=expected_version,
        )
        return employee_id

    def restore_employee(
        self,
        raw_id: int | str,
        *,
        current_user: AppUser | None = None,
    ) -> int:
        """Validate ID, authorize, and restore a soft-deleted employee."""
        actor = _require_write_permission(current_user)
        employee_id = validate_employee_id(raw_id)
        self._repository.restore(employee_id, actor_username=actor)
        return employee_id

    def get_employee(self, raw_id: int | str) -> Employee | None:
        """Validate ID and return an active employee record if present."""
        employee_id = validate_employee_id(raw_id)
        return self._repository.get_by_id(employee_id)

    def list_employees(
        self,
        *,
        search: str | None = None,
        sort_by: str = "id",
        sort_dir: str = "asc",
        limit: int = 500,
        offset: int = 0,
    ) -> list[Employee]:
        """List active employees ordered safely with optional search and pagination."""
        return self._repository.list_all(
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            limit=limit,
            offset=offset,
        )

    def list_employees_page(
        self,
        *,
        search: str | None = None,
        sort_by: str = "id",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 25,
    ) -> EmployeePage:
        """Return a paginated slice of active employees along with total record count."""
        if page < 1:
            raise ValidationError("Page number must be at least 1.")
        if not (1 <= page_size <= 500):
            raise ValidationError("Page size must be between 1 and 500.")

        total_count = self._repository.count_all(search=search)
        total_pages = 1 if total_count == 0 else math.ceil(total_count / page_size)
        clamped_page = min(page, total_pages)
        offset = (clamped_page - 1) * page_size
        items = self._repository.list_all(
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            limit=page_size,
            offset=offset,
        )
        return EmployeePage(
            items=items,
            total_count=total_count,
            page=clamped_page,
            page_size=page_size,
        )

    def list_deleted_employees(self, *, limit: int = 100) -> list[Employee]:
        """List soft-deleted employees available for restoration."""
        return self._repository.list_deleted(limit=limit)

    def list_audit_logs(
        self,
        *,
        employee_id: int | None = None,
        limit: int = 100,
    ) -> list[EmployeeAuditEntry]:
        """Return recent employee audit trail entries."""
        if employee_id is not None:
            employee_id = validate_employee_id(employee_id)
        return self._repository.list_audit_logs(employee_id=employee_id, limit=limit)

    def export_employees_csv(
        self,
        output_path: Path,
        *,
        search: str | None = None,
        sort_by: str = "id",
        sort_dir: str = "asc",
    ) -> int:
        """Export matching active employees to CSV safely."""
        batch_size = 500
        offset = 0
        exported = 0

        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Id", "Name", "Salary", "Version", "UpdatedAt"])
            while True:
                batch = self._repository.list_all(
                    search=search,
                    sort_by=sort_by,
                    sort_dir=sort_dir,
                    limit=batch_size,
                    offset=offset,
                )
                if not batch:
                    break
                for emp in batch:
                    writer.writerow(
                        [
                            emp.id,
                            _sanitize_csv_cell(emp.name),
                            f"{emp.salary:.2f}",
                            emp.version,
                            emp.updated_at.isoformat() if emp.updated_at else "",
                        ]
                    )
                    exported += 1
                if len(batch) < batch_size:
                    break
                offset += batch_size

        return exported
