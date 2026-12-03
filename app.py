"""Application entry point for the Employee Management System desktop UI."""

from config.logging_config import configure_logging
from ui.menu import run_menu


def main() -> None:
    """Initialize logging and launch the desktop UI."""
    configure_logging()
    run_menu()


if __name__ == "__main__":
    main()
