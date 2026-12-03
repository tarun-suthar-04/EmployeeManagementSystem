# Build Log & Interview Preparation Guide

This document records the chronological engineering progression of **Employee Management System** from an early prototype into a structured, authenticated, testable application. Each step lists what changed, which files were created or modified, why the pattern was chosen, and how to explain it in an interview.

---

## Build Sequence Summary

| Step | Milestone | Files Created / Updated | Core Outcome |
| --- | --- | --- | --- |
| 1 | Environment Config & Packaging | `.env.example`, `.gitignore`, `requirements.txt`, `pyproject.toml`, `config/__init__.py`, `config/settings.py`, `config/db_config.py` | Removed hardcoded DB credentials; added pinned dependencies and validated env loading. |
| 2 | Domain Models, Exceptions & Logging | `models/__init__.py`, `models/employee.py`, `models/exceptions.py`, `config/logging_config.py` | Introduced typed `Employee` dataclass, domain exceptions, and rotating file + console logging. |
| 3 | Connection Pooling & Repository | `database/__init__.py`, `database/db_connection.py`, `database/repository.py`, `database/main.py` | Added thread-safe pooling, exception-safe `cursor()` context manager, `rowcount` checks, deterministic SQL, and parameterized search. |
| 4 | Service Validation & Entry Point | `services/__init__.py`, `services/employee_service.py`, `app.py` | Enforced strict `int`/`str`/`Decimal` validation before DB calls and added a clean top-level entry point. |
| 5 | Side-Effect-Free Tkinter UI | `ui/__init__.py`, `ui/menu.py` | Removed import-time `mainloop()`, added search, row selection, delete confirmation, scrollbars, and async worker threads. |
| 6 | Automated Unit Tests & CI | `tests/__init__.py`, `tests/test_config.py`, `tests/test_connection.py`, `tests/test_repository.py`, `tests/test_service.py`, `.github/workflows/ci.yml` | Replaced broken setup script with unit tests and added GitHub Actions CI. |
| 7 | Initial Documentation Sync | `BUILDLOG.md`, `ReadMe.md`, `PROJECT_HEALTH.md`, `ARCHITECTURE.md`, `FEATURES.md`, `SECURITY.md`, `CONTEXT.md` | Aligned initial markdown docs with refactored codebase. |
| 8 | Schema Versioning & Migrations | `schema.sql`, `migrations/001_initial_schema.sql`, `migrations/002_auth_audit_and_versioning.sql`, `database/migrate.py` | Added versioned SQL migrations tracked via `SchemaMigrations`, plus `Version`, `CreatedAt`, `UpdatedAt`, `AppUser`, and `EmployeeAudit`. |
| 9 | Auth, RBAC & Concurrency Models | `models/user.py`, `models/audit.py`, `models/employee.py`, `models/exceptions.py`, `models/__init__.py` | Added `UserRole` (`admin`, `editor`, `viewer`), `AppUser`, `EmployeeAuditEntry`, and concurrency/auth exceptions. |
| 10 | Optimistic Locking & Audit Log | `database/repository.py`, `database/user_repository.py` | Enforced transactional `SELECT ... FOR UPDATE` + `WHERE Id = %s AND Version = %s` locking, `EmployeeAudit` inserts, allowlisted sorting, and `count_all()`. |
| 11 | AuthService, RBAC & CSV Export | `services/auth_service.py`, `services/employee_service.py`, `database/seed_admin.py` | Added PBKDF2-HMAC-SHA256 password hashing, RBAC write checks, pagination (`EmployeePage`), and formula-safe CSV export. |
| 12 | Full Desktop UI Upgrade | `ui/menu.py` | Added modal Login / first-admin Bootstrap dialog, Add User dialog, Audit Log viewer, column sorting, pagination controls, and CSV export. |
| 13 | Expanded Tests & Live MySQL CI | `tests/test_auth.py`, `tests/test_migrations.py`, `tests/test_integration_mysql.py`, `tests/test_repository.py`, `tests/test_service.py`, `.github/workflows/ci.yml` | Expanded unit + live MySQL integration tests and added a `mysql:8.0` service job in CI. |
| 14 | Git History Scrub & IDE Untracking | `.git` history (`git filter-repo`), `git rm -r --cached .idea` | Replaced historical credentials in all commits via `git filter-repo` and untracked `.idea/` files. |
| 15 | Soft Deletes, User Lifecycle & QA CI | `schema.sql`, `migrations/003_soft_delete_and_audit_restore.sql`, `models/`, `database/`, `services/`, `ui/menu.py`, `.github/workflows/ci.yml`, `tests/` | Added recoverable soft deletes (`DeletedAt` + `Restore`), admin user management (role/status/password reset), and `ruff`/`mypy`/`pip-audit` CI checks. |
| 16 | Least-Privilege Migration Hardening | `database/migrate.py`, `tests/test_migrations.py` | Checked `information_schema.tables` before `CREATE TABLE`, added `EMPLOYEE_MIGRATION_DB_USER`/`PASSWORD` DDL override and MySQL `1142` error handling; applied `003` on local MySQL 8.0.43 (45 tests total). |

---

## Detailed Step-by-Step Log

### Step 1 — Environment Configuration & Packaging
* **Created**: `.env.example`, `requirements.txt`, `pyproject.toml`, `config/__init__.py`, `config/settings.py`
* **Updated**: `.gitignore`, `config/db_config.py`
* **What was changed**: Removed plaintext `"user": "REDACTED_USER"` / `"password": "REDACTED_PASSWORD"`; built `DatabaseSettings` and `load_database_settings()` reading `EMPLOYEE_DB_*` variables with validation and TLS options (`EMPLOYEE_DB_SSL_CA`, `EMPLOYEE_DB_SSL_VERIFY_CERT`).
* **Interview talking point**: Environment-based config follows the **12-Factor App** pattern, fails fast with `ConfigurationError`, and keeps `.env` out of Git while `.env.example` documents required keys safely.

### Step 2 — Domain Models, Exceptions & Structured Logging
* **Created**: `models/__init__.py`, `models/employee.py`, `models/exceptions.py`, `config/logging_config.py`
* **What was changed**: Defined frozen `Employee` (`Decimal` salary), `AppError` exception hierarchy, and `RotatingFileHandler` logging to `logs/app.log`.
* **Interview talking point**: `Decimal` avoids IEEE-754 binary float rounding errors for `DECIMAL(10, 2)` currency columns; custom domain exceptions keep SQL driver codes out of the UI.

### Step 3 — Connection Pooling & Repository Layer
* **Created**: `database/__init__.py`, `database/repository.py`
* **Updated**: `database/db_connection.py`, `database/main.py`
* **What was changed**: Consolidated duplicate `get_connection()` functions into `DatabaseConnectionManager` (`MySQLConnectionPool` + `threading.Lock`) and an exception-safe `cursor(commit=...)` context manager.
* **Interview talking point**: Pooling avoids repeated TCP/MySQL auth handshakes; `try / except / finally` guarantees `rollback()` on failure and `close()` on every exit path.

### Step 4 — Service Validation & Entry Point
* **Created**: `services/__init__.py`, `services/employee_service.py`, `app.py`
* **What was changed**: Validated positive 32-bit `Id` (explicitly rejecting `bool`), stripped non-blank `Name` (`<= 100`), and finite `Decimal` `Salary` (`0.00..99999999.99`, <= 2 decimal places). Added `app.py` to eliminate double module loading.
* **Interview talking point**: Service-layer validation fails fast before acquiring a DB connection and ensures consistent rules regardless of UI or CLI caller.

### Step 5 — Side-Effect-Free Tkinter UI
* **Created**: `ui/__init__.py`
* **Updated**: `ui/menu.py`
* **What was changed**: Moved window creation and `mainloop()` into `run_menu()`, added row selection, delete confirmation, search bar, scrollbar, status bar, and background worker threads (`threading.Thread` + `root.after`).
* **Interview talking point**: Tkinter is not thread-safe, so DB I/O runs on daemon worker threads while widget updates are scheduled back onto the main Tk event loop via `root.after(0, ...)`.

### Steps 6–7 — Initial Unit Tests, CI & Documentation
* **Created/Updated**: `tests/`, `.github/workflows/ci.yml`, `ReadMe.md`, `PROJECT_HEALTH.md`, `ARCHITECTURE.md`, `FEATURES.md`, `SECURITY.md`, `CONTEXT.md`
* **What was changed**: Replaced the broken `tests/test_connection.py` DDL script with real `unittest.mock` tests and synchronized project docs.

### Step 8 — Schema Versioning & SQL Migrations
* **Created**: `migrations/001_initial_schema.sql`, `migrations/002_auth_audit_and_versioning.sql`, `database/migrate.py`
* **Updated**: `schema.sql`
* **What was changed**:
  * Added `Version`, `CreatedAt`, and `UpdatedAt` columns to `Employee`.
  * Added `AppUser`, `EmployeeAudit`, and `SchemaMigrations` tables.
  * Built `apply_migrations()` in `database/migrate.py` to execute pending `.sql` files in lexical order and record them in `SchemaMigrations`.
* **Interview talking point**: Production databases evolve incrementally; tracked migrations prevent re-running destructive DDL and keep dev/staging/prod schemas consistent. Note also catching MySQL 8.0 vs MariaDB syntax differences (`ALTER TABLE ... ADD COLUMN` rather than MariaDB-only `ADD COLUMN IF NOT EXISTS`).

### Step 9 — Auth, RBAC & Concurrency Models
* **Created**: `models/user.py`, `models/audit.py`
* **Updated**: `models/employee.py`, `models/exceptions.py`, `models/__init__.py`
* **What was changed**: Added `UserRole` (`admin`, `editor`, `viewer`), `AppUser` (explicitly excluding `password_hash`), `EmployeeAuditEntry`, and `AuthenticationError`, `AuthorizationError`, `ConcurrentModificationError`, `DuplicateUserError`.
* **Interview talking point**: Separating `AppUser` from `StoredUserRecord` prevents password hashes from accidentally leaking into UI state or logs.

### Step 10 — Optimistic Locking, Audit Trail & Allowlisted Sorting
* **Created**: `database/user_repository.py`
* **Updated**: `database/repository.py`
* **What was changed**:
  * `update()` and `delete()` run inside a single transaction: `SELECT ... FOR UPDATE`, check `expected_version` -> raise `ConcurrentModificationError` on mismatch, execute `UPDATE`/`DELETE ... WHERE Id = %s AND Version = %s`, and write an `EmployeeAudit` entry (`INSERT` / `UPDATE` / `DELETE` with actor username and old/new values).
  * `list_all()` validates `sort_by` and `sort_dir` against strict allowlists (`_SORT_COLUMN_MAP`, `_SORT_DIRECTION_MAP`) and adds `count_all()` for pagination.
* **Interview talking point**:
  * *Why optimistic locking?* Two operators editing the same record simultaneously won't silently overwrite each other's changes (preventing lost updates) without holding long database locks while forms sit open.
  * *Why allowlist sort columns?* Parameterized placeholders (`%s`) only bind values, not SQL identifiers (`ORDER BY` column names), so an allowlist prevents SQL injection on sort parameters.

### Step 11 — AuthService, RBAC & Formula-Safe CSV Export
* **Created**: `services/auth_service.py`, `database/seed_admin.py`
* **Updated**: `services/employee_service.py`
* **What was changed**:
  * Implemented PBKDF2-HMAC-SHA256 (`600,000` iterations, 16-byte random salt via `secrets.token_bytes`, constant-time `hmac.compare_digest` verification).
  * Enforced RBAC in `EmployeeService` (`viewer` cannot add/update/delete; only `admin` can create users once bootstrapped).
  * Added `list_employees_page()` (`EmployeePage`) and `export_employees_csv()` which prefixes leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'` to prevent spreadsheet formula injection.
* **Interview talking point**:
  * *Why PBKDF2 + salt + `compare_digest`?* Salting prevents rainbow-table attacks, high iteration counts slow brute-forcing, and constant-time comparison prevents timing side-channel attacks.

### Step 12 — Full Desktop UI Upgrade
* **Updated**: `ui/menu.py`
* **What was changed**: Added `LoginDialog` (supporting both login and first-time admin bootstrap when `AppUser` is empty), `CreateUserDialog` (admin-only), `AuditLogDialog`, clickable column-header sorting, pagination (`Previous` / `Next` / page counter), `Export CSV`, and automatic disabling of write buttons for `viewer` users.

### Step 13 — Expanded Tests & Live MySQL CI
* **Created**: `tests/test_auth.py`, `tests/test_migrations.py`, `tests/test_integration_mysql.py`
* **Updated**: `tests/test_repository.py`, `tests/test_service.py`, `.github/workflows/ci.yml`
* **What was changed**: Expanded suite with offline unit tests and a live MySQL integration test running against a `mysql:8.0` container in GitHub Actions or locally with `EMPLOYEE_TEST_MYSQL=1`.

### Step 14 — Git History Scrub & IDE Untracking
* **What was changed**:
  * Ran `git filter-repo --replace-text ... --force` to purge old credentials from all historical commits (`git log -S` returns zero matches).
  * Ran `git rm -r --cached .idea` to remove `.idea/` IDE files from Git tracking while preserving local IDE configuration.

### Step 15 — Soft Deletes, User Lifecycle Management & QA CI Gates
* **Created**: `migrations/003_soft_delete_and_audit_restore.sql`
* **Updated**: `schema.sql`, `models/employee.py`, `models/exceptions.py`, `models/__init__.py`, `database/repository.py`, `database/user_repository.py`, `services/auth_service.py`, `services/employee_service.py`, `ui/menu.py`, `.github/workflows/ci.yml`, `tests/`
* **What was changed**:
  * Converted hard `DELETE` into recoverable soft deletes (`Employee.DeletedAt`) with a `Deleted Records` restore dialog and `RESTORE` audit events.
  * Upgraded `CreateUserDialog` to `ManageUsersDialog` allowing admins to list users, toggle active/inactive status, change roles, and reset passwords while blocking self-lockout/self-demotion.
  * Added `ruff`, `mypy`, and `pip-audit` checks to `.github/workflows/ci.yml` and expanded the test suite to 44 tests (43 offline unit tests + 1 live MySQL test).
* **Interview talking point**:
  * *Why soft deletes (`DeletedAt`)?* Hard deletes destroy operational context and break recovery from accidental deletions. Soft deletes filter `WHERE DeletedAt IS NULL` in active queries while allowing controlled restoration with full audit history.
  * *Why block admin self-deactivation/demotion?* Without a self-lockout guard, the sole administrator could accidentally disable their own account and lock everyone out of user administration.

### Step 16 — Least-Privilege Migration Hardening & Local DB Verification
* **Updated**: `database/migrate.py`, `tests/test_migrations.py`
* **What was changed**:
  * Checked `information_schema.tables` before issuing `CREATE TABLE IF NOT EXISTS SchemaMigrations` (because MySQL checks `CREATE` privilege even when a table already exists).
  * Added optional `EMPLOYEE_MIGRATION_DB_USER` / `EMPLOYEE_MIGRATION_DB_PASSWORD` env overrides in `build_migration_manager()` and translated MySQL `1142` (`command denied`) into an actionable `DatabaseError`.
  * Verified local MySQL 8.0.43 password rotation (old password rejected with `1045`), applied `migrations/003_soft_delete_and_audit_restore.sql`, and recorded `001..003` in `SchemaMigrations`.
* **Interview talking point**:
  * *Why did `python -m database.migrate` hit error `1142` under `employee_app`?* Because in production, the runtime application account follows **least privilege** (DML only: `SELECT`, `INSERT`, `UPDATE`, `DELETE`) and should never hold `CREATE` or `ALTER` DDL privileges—migrations run under a separate admin/migration role.

---

## Quick Verification Commands

```powershell
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Bytecode syntax check
python -m compileall -q app.py config database models services ui tests

# Run automated unit tests (44 unit tests; integration test skipped unless EMPLOYEE_TEST_MYSQL=1)
python -m unittest discover -s tests -v

# Initialize schema / migrations (requires MySQL + configured .env)
python -m database.migrate
python -m database.seed_admin

# Launch desktop application
python app.py
```
