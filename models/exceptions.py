"""Domain exceptions and configuration errors for the Employee Management System."""


class AppError(Exception):
    """Base application error."""


class ConfigurationError(AppError):
    """Raised when required configuration or environment variables are invalid or missing."""


class ValidationError(AppError):
    """Raised when user or domain input fails validation rules."""


class AuthenticationError(AppError):
    """Raised when login credentials are invalid or the account is disabled."""


class AuthorizationError(AppError):
    """Raised when the current user lacks permission for an operation."""


class DatabaseError(AppError):
    """Raised when a database operation fails."""


class DuplicateEmployeeError(DatabaseError):
    """Raised when attempting to insert an employee ID that already exists."""


class DuplicateUserError(DatabaseError):
    """Raised when attempting to create a username that already exists."""


class EmployeeNotFoundError(DatabaseError):
    """Raised when an update, delete, or restore targets a missing employee ID."""


class UserNotFoundError(DatabaseError):
    """Raised when a user management action targets a non-existent user ID."""


class ConcurrentModificationError(DatabaseError):
    """Raised when an employee record was modified by another user before saving."""
