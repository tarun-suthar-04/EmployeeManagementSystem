"""Employee audit trail domain model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class EmployeeAuditEntry:
    """Represents an immutable audit log entry for an Employee mutation."""

    audit_id: int
    employee_id: int
    action: str
    actor_username: str
    old_name: str | None
    old_salary: Decimal | None
    new_name: str | None
    new_salary: Decimal | None
    changed_at: datetime | None
