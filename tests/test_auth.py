"""Unit tests for AuthService password hashing, authentication, and user lifecycle RBAC."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

from database.user_repository import StoredUserRecord
from models.exceptions import AuthenticationError, AuthorizationError, ValidationError
from models.user import AppUser, UserRole
from services.auth_service import AuthService, hash_password, verify_password


class AuthServiceTests(unittest.TestCase):
    def test_password_hashing_and_constant_time_verification(self) -> None:
        hashed = hash_password("StrongPass123!")
        self.assertTrue(hashed.startswith("pbkdf2_sha256$"))
        self.assertTrue(verify_password("StrongPass123!", hashed))
        self.assertFalse(verify_password("WrongPass123!", hashed))

    def test_short_password_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            hash_password("short")

    def test_bootstrap_first_admin_succeeds_without_actor(self) -> None:
        repo = MagicMock()
        repo.count_users.return_value = 0
        repo.create_user.return_value = AppUser(id=1, username="admin", role=UserRole.ADMIN)
        auth = AuthService(repo)

        created = auth.register_user("admin", "AdminPass123!", UserRole.ADMIN)
        self.assertEqual(created.username, "admin")
        self.assertEqual(created.role, UserRole.ADMIN)

    def test_non_admin_cannot_create_update_or_reset_users(self) -> None:
        repo = MagicMock()
        repo.count_users.return_value = 1
        auth = AuthService(repo)
        editor = AppUser(id=2, username="ed", role=UserRole.EDITOR)

        with self.assertRaises(AuthorizationError):
            auth.register_user("newuser", "StrongPass123!", UserRole.VIEWER, actor=editor)
        with self.assertRaises(AuthorizationError):
            auth.update_user(3, UserRole.ADMIN, True, actor=editor)
        with self.assertRaises(AuthorizationError):
            auth.reset_password(3, "NewStrong123!", actor=editor)

    def test_admin_cannot_deactivate_or_demote_self(self) -> None:
        repo = MagicMock()
        auth = AuthService(repo)
        admin = AppUser(id=1, username="admin", role=UserRole.ADMIN)

        with self.assertRaises(ValidationError):
            auth.update_user(1, UserRole.EDITOR, True, actor=admin)
        with self.assertRaises(ValidationError):
            auth.update_user(1, UserRole.ADMIN, False, actor=admin)
        repo.update_role_and_status.assert_not_called()

    def test_admin_can_update_other_user_and_reset_password(self) -> None:
        repo = MagicMock()
        updated_user = AppUser(id=5, username="alice", role=UserRole.EDITOR, is_active=False)
        repo.update_role_and_status.return_value = updated_user
        auth = AuthService(repo)
        admin = AppUser(id=1, username="admin", role=UserRole.ADMIN)

        result = auth.update_user(5, UserRole.EDITOR, False, actor=admin)
        self.assertEqual(result, updated_user)
        repo.update_role_and_status.assert_called_once_with(5, UserRole.EDITOR, False)

        auth.reset_password(5, "RotatedPass123!", actor=admin)
        called_id, called_hash = repo.update_password_hash.call_args[0]
        self.assertEqual(called_id, 5)
        self.assertTrue(verify_password("RotatedPass123!", called_hash))

    def test_authenticate_rejects_bad_password_and_inactive_accounts(self) -> None:
        repo = MagicMock()
        stored_hash = hash_password("Secret1234!")
        active_user = AppUser(id=1, username="alice", role=UserRole.EDITOR, is_active=True)
        inactive_user = AppUser(id=2, username="bob", role=UserRole.VIEWER, is_active=False)

        repo.get_by_username.return_value = StoredUserRecord(active_user, stored_hash)
        auth = AuthService(repo)

        self.assertEqual(auth.authenticate("alice", "Secret1234!"), active_user)
        with self.assertRaises(AuthenticationError):
            auth.authenticate("alice", "WrongPass!")

        repo.get_by_username.return_value = StoredUserRecord(inactive_user, stored_hash)
        with self.assertRaises(AuthenticationError):
            auth.authenticate("bob", "Secret1234!")


if __name__ == "__main__":
    unittest.main()
