# Architecture

## Current architecture

```text
Entry point (app.py)
       |
       v
Tkinter UI (ui/menu.py - LoginDialog, EmployeeManagementUI, AuditLogDialog)
       |  [Background worker threads -> root.after()]
       +-----------------------------+
       v                             v
AuthService                    EmployeeService
(services/auth_service.py)     (services/employee_service.py)
       |                             |
       v                             v
UserRepository                 EmployeeRepository
(database/user_repository.py)  (database/repository.py)
       |                             |
       +--------------+--------------+
                      v
         DatabaseConnectionManager
         (database/db_connection.py - MySQLConnectionPool + cursor())
                      |
                      v
         MySQL (Employee, AppUser, EmployeeAudit, SchemaMigrations)
```

## Components

| Component | Responsibility |
| --- | --- |
| `app.py` | Primary application entry point; initializes logging and starts `run_menu()`. |
| `config/settings.py` & `config/db_config.py` | Loads and validates `EMPLOYEE_DB_*` environment variables (and optional `.env`), pool size, timeout, and TLS options. |
| `config/logging_config.py` | Configures rotating file (`logs/app.log`) and console logging. |
| `models/` | `Employee` (with `Version`, timestamps), `AppUser` & `UserRole`, `EmployeeAuditEntry`, and domain/auth/concurrency exceptions. |
| `database/db_connection.py` | Thread-safe `MySQLConnectionPool` wrapper and `cursor(commit=...)` context manager with guaranteed rollback/close. |
| `database/repository.py` | Parameterized SQL for `Employee` and `EmployeeAudit`, `FOR UPDATE` optimistic locking, allowlisted `ORDER BY`, search, and pagination counts. |
| `database/user_repository.py` | Parameterized SQL for `AppUser` creation, lookup, and count. |
| `database/migrate.py` & `migrations/` | Idempotent SQL migration runner tracked via `SchemaMigrations`. |
| `database/seed_admin.py` | Safe CLI utility for creating the initial admin user without hardcoded secrets. |
| `database/main.py` | Backward-compatible PascalCase facade delegating to `EmployeeService`. |
| `services/auth_service.py` | PBKDF2-HMAC-SHA256 password hashing, constant-time verification, and admin-guarded user creation. |
| `services/employee_service.py` | Input validation, RBAC write enforcement, pagination (`EmployeePage`), audit queries, and formula-safe CSV export. |
| `ui/menu.py` | Side-effect-free Tkinter desktop UI with login/bootstrap, user creation, CRUD, sorting, pagination, CSV export, and audit viewer. |
| `tests/` | `unittest` unit tests plus optional live MySQL integration tests (`test_integration_mysql.py`). |

## Architectural improvements implemented

- **Zero import side effects & no double-module loading**: `ui/menu.py` builds widgets only when `run_menu()` is called and does not import `database/main.py`.
- **Optimistic concurrency & transactional auditing**: Every `update`/`delete` checks `Version` inside a transaction and logs before/after state to `EmployeeAudit`.
- **Clean layer isolation**: UI code contains no SQL or `mysql.connector` imports; business validation and RBAC live in `services/`.
