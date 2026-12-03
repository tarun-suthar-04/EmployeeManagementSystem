"""Credential-free database configuration accessor."""

from config.settings import DatabaseSettings, load_database_settings


def get_db_config() -> dict[str, object]:
    """Return validated MySQL connector keyword arguments from the environment."""
    return load_database_settings().to_connector_kwargs()


def get_database_settings() -> DatabaseSettings:
    """Return structured DatabaseSettings loaded from the environment."""
    return load_database_settings()
