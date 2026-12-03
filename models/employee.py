"""Employee domain model."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Employee:
    """Represents a persisted employee record with optimistic-locking version and soft-delete state."""

    id: int
    name: str
    salary: Decimal
    version: int = 1
    created_at: datetime | None = None
    updated_at: datetime | None = None
    deleted_at: datetime | None = None
