# Architecture

## Current architecture

```text
Entry point (app.py)
       |
       v
Tkinter UI (ui/menu.py - LoginDialog, EmployeeManagementUI,
            ManageUsersDialog, DeletedEmployeesDialog, AuditLogDialog)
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
| `models/` | `Employee` (with `Version`, timestamps, `DeletedAt`), `AppUser` & `UserRole`, `EmployeeAuditEntry`, and domain/auth/concurrency exceptions. |
| `database/db_connection.py` | Thread-safe `MySQLConnectionPool` wrapper and `cursor(commit=...)` context manager with guaranteed rollback/close. |
| `database/repository.py` | Parameterized SQL for `Employee` and `EmployeeAudit`, `FOR UPDATE` optimistic locking, `DeletedAt` soft deletes + `restore()`, allowlisted `ORDER BY`, search, and pagination counts. |
| `database/user_repository.py` | Parameterized SQL for `AppUser` creation, lookup, listing, role/status updates, and password hash updates. |
| `database/migrate.py` & `migrations/` | Idempotent SQL migration runner (`001..003`) tracked via `SchemaMigrations` with optional `EMPLOYEE_MIGRATION_DB_USER` DDL override. |
| `database/seed_admin.py` | Safe CLI utility for creating the initial admin user without hardcoded secrets. |
| `database/main.py` | Backward-compatible PascalCase facade delegating to `EmployeeService`. |
| `services/auth_service.py` | PBKDF2-HMAC-SHA256 password hashing, constant-time verification, admin user lifecycle management, and self-lockout protection. |
| `services/employee_service.py` | Input validation, RBAC write enforcement, soft-delete restoration, pagination (`EmployeePage`), audit queries, and formula-safe CSV export. |
| `ui/menu.py` | Side-effect-free Tkinter desktop UI with login/bootstrap, user management, deleted-record restore, CRUD, sorting, pagination, CSV export, and audit viewer. |
| `tests/` | `unittest` unit tests plus optional live MySQL integration tests (`test_integration_mysql.py`). |

## Architectural improvements implemented

- **Zero import side effects & no double-module loading**: `ui/menu.py` builds widgets only when `run_menu()` is called and does not import `database/main.py`.
- **Optimistic concurrency, soft deletes & transactional auditing**: Every `update`/`delete`/`restore` checks `Version` and `DeletedAt` inside a transaction and logs state changes to `EmployeeAudit`.
- **Separation of DDL vs DML privileges**: Runtime operations use least-privilege `employee_app` (`SELECT/INSERT/UPDATE/DELETE`), while `database/migrate.py` supports separate DDL credentials (`EMPLOYEE_MIGRATION_DB_USER`).
- **Clean layer isolation**: UI code contains no SQL or `mysql.connector` imports; business validation and RBAC live in `services/`.
