"""Environment-based application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from models.exceptions import ConfigurationError

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_ENV_PATH = _PROJECT_ROOT / ".env"


def load_env_file(env_path: Path | None = None) -> None:
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    path = env_path or _DEFAULT_ENV_PATH
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_int(name: str, raw: str, *, minimum: int, maximum: int) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be an integer.") from exc
    if not (minimum <= value <= maximum):
        raise ConfigurationError(
            f"Environment variable {name} must be between {minimum} and {maximum}."
        )
    return value


def _parse_bool(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """Validated MySQL connection settings loaded from environment variables."""

    host: str
    port: int
    user: str
    password: str
    database: str
    pool_size: int = 5
    connection_timeout: int = 10
    ssl_ca: str | None = None
    ssl_verify_cert: bool = False

    def to_connector_kwargs(self) -> dict[str, object]:
        """Convert settings to keyword arguments accepted by mysql.connector."""
        kwargs: dict[str, object] = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "database": self.database,
            "connection_timeout": self.connection_timeout,
            "charset": "utf8mb4",
            "use_unicode": True,
        }
        if self.ssl_ca:
            kwargs["ssl_ca"] = self.ssl_ca
            kwargs["ssl_verify_cert"] = self.ssl_verify_cert
        return kwargs


def load_database_settings(*, env_path: Path | None = None) -> DatabaseSettings:
    """Load and validate database settings from environment variables (and optional .env)."""
    load_env_file(env_path)

    host = os.environ.get("EMPLOYEE_DB_HOST", "localhost").strip()
    user = os.environ.get("EMPLOYEE_DB_USER", "").strip()
    password = os.environ.get("EMPLOYEE_DB_PASSWORD", "")
    database = os.environ.get("EMPLOYEE_DB_NAME", "employee_db").strip()

    missing = []
    if not host:
        missing.append("EMPLOYEE_DB_HOST")
    if not user:
        missing.append("EMPLOYEE_DB_USER")
    if not password:
        missing.append("EMPLOYEE_DB_PASSWORD")
    if not database:
        missing.append("EMPLOYEE_DB_NAME")

    if missing:
        joined = ", ".join(missing)
        raise ConfigurationError(
            f"Missing required database environment variable(s): {joined}. "
            "Copy .env.example to .env or set them in your environment."
        )

    port = _parse_int(
        "EMPLOYEE_DB_PORT",
        os.environ.get("EMPLOYEE_DB_PORT", "3306"),
        minimum=1,
        maximum=65535,
    )
    pool_size = _parse_int(
        "EMPLOYEE_DB_POOL_SIZE",
        os.environ.get("EMPLOYEE_DB_POOL_SIZE", "5"),
        minimum=1,
        maximum=32,
    )
    timeout = _parse_int(
        "EMPLOYEE_DB_TIMEOUT",
        os.environ.get("EMPLOYEE_DB_TIMEOUT", "10"),
        minimum=1,
        maximum=120,
    )
    ssl_ca = os.environ.get("EMPLOYEE_DB_SSL_CA", "").strip() or None
    ssl_verify_cert = _parse_bool(os.environ.get("EMPLOYEE_DB_SSL_VERIFY_CERT", "false"))

    return DatabaseSettings(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        pool_size=pool_size,
        connection_timeout=timeout,
        ssl_ca=ssl_ca,
        ssl_verify_cert=ssl_verify_cert,
    )
