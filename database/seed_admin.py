"""CLI utility to create the initial administrator account safely without hardcoded secrets."""

from __future__ import annotations

import getpass
import os

from config.logging_config import configure_logging
from models.user import UserRole
from services.auth_service import AuthService


def main() -> None:
    """Prompt for or read env credentials to bootstrap the first admin user."""
    configure_logging()
    auth = AuthService()
    if auth.has_any_users():
        print("An application user already exists. Use an admin session to add more users.")
        return

    username = os.environ.get("EMPLOYEE_ADMIN_USER", "").strip()
    if not username:
        username = input("Initial admin username: ").strip()

    password = os.environ.get("EMPLOYEE_ADMIN_PASSWORD", "")
    if not password:
        password = getpass.getpass("Initial admin password (min 8 chars): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            raise SystemExit("Passwords do not match.")

    user = auth.register_user(username, password, UserRole.ADMIN)
    print(f"Created initial admin user '{user.username}' (id={user.id}).")


if __name__ == "__main__":
    main()
