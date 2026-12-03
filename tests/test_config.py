"""Unit tests for environment-based configuration loading."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config.db_config import get_db_config
from config.settings import load_database_settings
from models.exceptions import ConfigurationError


class ConfigSettingsTests(unittest.TestCase):
    def test_missing_credentials_raises_configuration_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_env = Path(tmp_dir) / ".env"
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(ConfigurationError):
                    load_database_settings(env_path=missing_env)

    def test_loads_settings_from_env_and_optional_dotenv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_file = Path(tmp_dir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "# comment line",
                        "EMPLOYEE_DB_HOST=db.internal",
                        "EMPLOYEE_DB_PORT=3307",
                        "EMPLOYEE_DB_USER=app_user",
                        "EMPLOYEE_DB_PASSWORD='secret-value'",
                        "EMPLOYEE_DB_NAME=hr_prod",
                        "EMPLOYEE_DB_POOL_SIZE=8",
                        "EMPLOYEE_DB_TIMEOUT=15",
                        "EMPLOYEE_DB_SSL_CA=/etc/ssl/ca.pem",
                        "EMPLOYEE_DB_SSL_VERIFY_CERT=true",
                    ]
                ),
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"EMPLOYEE_DB_HOST": "override.internal"}, clear=True):
                settings = load_database_settings(env_path=env_file)

        self.assertEqual(settings.host, "override.internal")
        self.assertEqual(settings.port, 3307)
        self.assertEqual(settings.user, "app_user")
        self.assertEqual(settings.password, "secret-value")
        self.assertEqual(settings.database, "hr_prod")
        self.assertEqual(settings.pool_size, 8)
        self.assertEqual(settings.connection_timeout, 15)
        self.assertEqual(settings.ssl_ca, "/etc/ssl/ca.pem")
        self.assertTrue(settings.ssl_verify_cert)

        connector_kwargs = settings.to_connector_kwargs()
        self.assertEqual(connector_kwargs["charset"], "utf8mb4")
        self.assertEqual(connector_kwargs["ssl_ca"], "/etc/ssl/ca.pem")
        self.assertTrue(connector_kwargs["ssl_verify_cert"])

    def test_invalid_port_raises_configuration_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_env = Path(tmp_dir) / ".env"
            env = {
                "EMPLOYEE_DB_USER": "app_user",
                "EMPLOYEE_DB_PASSWORD": "secret",
                "EMPLOYEE_DB_PORT": "99999",
            }
            with patch.dict(os.environ, env, clear=True):
                with self.assertRaises(ConfigurationError):
                    load_database_settings(env_path=missing_env)

    def test_get_db_config_reflects_environment(self) -> None:
        env = {
            "EMPLOYEE_DB_HOST": "localhost",
            "EMPLOYEE_DB_USER": "app_user",
            "EMPLOYEE_DB_PASSWORD": "secret",
            "EMPLOYEE_DB_NAME": "employee_db",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = get_db_config()
        self.assertEqual(cfg["user"], "app_user")
        self.assertEqual(cfg["database"], "employee_db")


if __name__ == "__main__":
    unittest.main()
