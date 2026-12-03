# Employee Management System (Python + MySQL + Tkinter)

## Project Overview

The **Employee Management System** is a Python desktop application for managing employee records (`Id`, `Name`, `Salary`) using **Tkinter** (`ttk`) for the graphical interface and **MySQL** for persistence.

## Features

- Application login with PBKDF2-HMAC-SHA256 password hashing, role-based access control (`admin`, `editor`, `viewer`), and admin user management (`Manage Users`)
- Add, update, soft-delete (`DeletedAt`), and restore (`Deleted Records`) employee records with validation and confirmation
- Optimistic locking (`Version` column) to prevent silent lost updates during concurrent edits
- Transactional `EmployeeAudit` trail (`INSERT`, `UPDATE`, `DELETE`, `RESTORE`) recording actor, action, and before/after values
- Search/filter by employee ID or name, clickable column sorting, and pagination (`Previous` / `Next`)
- Formula-injection-safe CSV export and in-app Audit Log viewer
- Environment-based DB config (`.env` / `os.environ`), connection pooling, optional TLS, and versioned SQL migrations (`migrations/001..003`)
- Automated unit + MySQL integration tests and GitHub Actions CI (`ruff`, `mypy`, `pip-audit`, `unittest`)

## Tech Stack

- **Python 3.11+**
- **MySQL 8.x** (`InnoDB`, `utf8mb4`, `CHECK` constraints)
- **mysql-connector-python 9.4.0** (with connection pooling)
- **Tkinter / ttk** (Desktop GUI)

## Project Structure

```text
EmployeeManagementSystem/
├── app.py                     # Primary application entry point
├── schema.sql                 # Canonical database, auth, audit, and migration schema
├── migrations/                # Versioned SQL migration scripts (001..003)
├── requirements.txt           # Pinned runtime dependency
├── pyproject.toml             # Project metadata and linter/test config
├── .env.example               # Credential-free environment variable template
├── BUILDLOG.md                # Chronological build log and interview prep notes
├── config/
│   ├── settings.py            # Environment / .env loader and DatabaseSettings
│   ├── db_config.py           # Connector kwargs accessor
│   └── logging_config.py      # Rotating file and console logging setup
├── models/
│   ├── employee.py            # Frozen Employee dataclass (Decimal salary + version)
│   ├── user.py                # AppUser and UserRole (admin/editor/viewer)
│   ├── audit.py               # EmployeeAuditEntry dataclass
│   └── exceptions.py          # Domain, auth, concurrency, and config exceptions
├── database/
│   ├── db_connection.py       # Pooled DatabaseConnectionManager & cursor() helper
│   ├── repository.py          # EmployeeRepository (locking, audit, sorting, search)
│   ├── user_repository.py     # UserRepository for AppUser persistence
│   ├── migrate.py             # Tracked SQL migration runner
│   ├── seed_admin.py          # CLI utility to bootstrap initial admin account
│   └── main.py                # Backward-compatible PascalCase facade
├── services/
│   ├── auth_service.py        # PBKDF2 auth and RBAC user management
│   └── employee_service.py    # Validation, RBAC enforcement, pagination, CSV export
├── ui/
│   └── menu.py                # Side-effect-free Tkinter UI (login, CRUD, audit, export)
└── tests/
    ├── test_auth.py
    ├── test_config.py
    ├── test_connection.py
    ├── test_integration_mysql.py
    ├── test_migrations.py
    ├── test_repository.py
    └── test_service.py
```

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/tarun-suthar-04/EmployeeManagementSystem.git
   cd EmployeeManagementSystem
   ```

2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Database & Environment Setup

1. Copy `.env.example` to `.env` (gitignored) and configure your MySQL credentials:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Run [schema.sql](schema.sql) in MySQL as `root`, or run migrations using a DDL-privileged account (`EMPLOYEE_MIGRATION_DB_USER` / `EMPLOYEE_MIGRATION_DB_PASSWORD`, since least-privilege `employee_app` intentionally lacks `CREATE`/`ALTER`):
   ```powershell
   $env:EMPLOYEE_MIGRATION_DB_USER = "root"
   $env:EMPLOYEE_MIGRATION_DB_PASSWORD = "<root-password>"
   .\venv\Scripts\python.exe -m database.migrate
   Remove-Item Env:EMPLOYEE_MIGRATION_DB_USER, Env:EMPLOYEE_MIGRATION_DB_PASSWORD
   ```
3. Optionally create the initial admin user via CLI (`python -m database.seed_admin`) or create it directly in the startup UI prompt on first launch.

## Run the Application

```bash
python app.py
```

## Run Tests

```bash
python -m unittest discover -s tests -v
```
