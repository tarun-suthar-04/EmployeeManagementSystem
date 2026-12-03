"""Authentication, password hashing, and RBAC service."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from database.user_repository import UserRepository
from models.exceptions import AuthenticationError, AuthorizationError, ValidationError
from models.user import AppUser, UserRole

_PBKDF2_ALGORITHM = "sha256"
_PBKDF2_ITERATIONS = 600_000
_SALT_BYTES = 16
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
_MIN_PASSWORD_LENGTH = 8


def hash_password(password: str) -> str:
    """Hash a plaintext password with a random salt using PBKDF2-HMAC-SHA256."""
    if not isinstance(password, str) or len(password) < _MIN_PASSWORD_LENGTH or not password.strip():
        raise ValidationError(
            f"Password must be at least {_MIN_PASSWORD_LENGTH} non-whitespace characters."
        )
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    if not isinstance(password, str) or not stored_hash:
        return False

    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False

    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_digest = bytes.fromhex(parts[3])
    except ValueError:
        return False

    candidate = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected_digest)


def validate_username(raw_username: str) -> str:
    """Validate and normalize an application username."""
    if not isinstance(raw_username, str):
        raise ValidationError("Username must be text.")
    username = raw_username.strip()
    if not _USERNAME_PATTERN.match(username):
        raise ValidationError(
            "Username must be 3-50 characters using letters, numbers, '.', '_', or '-'."
        )
    return username


class AuthService:
    """Handles user authentication, account creation, and RBAC checks."""

    def __init__(self, user_repository: UserRepository | None = None) -> None:
        self._users = user_repository or UserRepository()

    def has_any_users(self) -> bool:
        """Return True if at least one AppUser exists in the database."""
        return self._users.count_users() > 0

    def authenticate(self, raw_username: str, password: str) -> AppUser:
        """Authenticate username and password and return the active AppUser."""
        username = raw_username.strip() if isinstance(raw_username, str) else ""
        if not username or not isinstance(password, str) or not password:
            raise AuthenticationError("Username and password are required.")

        record = self._users.get_by_username(username)
        if record is None or not verify_password(password, record.password_hash):
            raise AuthenticationError("Invalid username or password.")

        if not record.user.is_active:
            raise AuthenticationError("This account is disabled. Contact an administrator.")

        return record.user

    def register_user(
        self,
        raw_username: str,
        password: str,
        role: UserRole = UserRole.VIEWER,
        *,
        actor: AppUser | None = None,
    ) -> AppUser:
        """Create a new user. Requires an admin actor once initial bootstrap is complete."""
        existing_count = self._users.count_users()
        if existing_count > 0:
            if actor is None or not actor.role.can_manage_users:
                raise AuthorizationError("Only administrators can create new application users.")
        elif role != UserRole.ADMIN:
            raise ValidationError("The first bootstrap account must have the 'admin' role.")

        username = validate_username(raw_username)
        password_hash = hash_password(password)
        return self._users.create_user(username, password_hash, role)

    def list_users(self, *, actor: AppUser) -> list[AppUser]:
        """List registered application users (admin only)."""
        if not actor.role.can_manage_users:
            raise AuthorizationError("Only administrators can view user accounts.")
        return self._users.list_users()
