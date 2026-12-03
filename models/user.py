"""Application user and RBAC role models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class UserRole(StrEnum):
    """Supported application authorization roles."""

    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"

    @property
    def can_write(self) -> bool:
        return self in {UserRole.ADMIN, UserRole.EDITOR}

    @property
    def can_manage_users(self) -> bool:
        return self == UserRole.ADMIN


@dataclass(frozen=True, slots=True)
class AppUser:
    """Authenticated application user (without password hash)."""

    id: int
    username: str
    role: UserRole
    is_active: bool = True
    created_at: datetime | None = None
