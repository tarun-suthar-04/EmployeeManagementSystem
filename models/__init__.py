"""Domain models package."""

from models.audit import EmployeeAuditEntry
from models.employee import Employee
from models.exceptions import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    ConcurrentModificationError,
    ConfigurationError,
    DatabaseError,
    DuplicateEmployeeError,
    DuplicateUserError,
    EmployeeNotFoundError,
    ValidationError,
)
from models.user import AppUser, UserRole

__all__ = [
    "AppError",
    "AppUser",
    "AuthenticationError",
    "AuthorizationError",
    "ConcurrentModificationError",
    "ConfigurationError",
    "DatabaseError",
    "DuplicateEmployeeError",
    "DuplicateUserError",
    "Employee",
    "EmployeeAuditEntry",
    "EmployeeNotFoundError",
    "UserRole",
    "ValidationError",
]
