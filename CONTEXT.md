# Project Context

## Purpose

Employee Management System is a desktop CRUD application for maintaining employee records. It provides an authenticated Tkinter (`ttk`) interface with role-based permissions, search/sort/pagination, CSV export, optimistic locking, and an audit trail backed by MySQL.

## Intended users

Local administrators, HR editors, and read-only viewers operating on a trusted workstation or local network connected to MySQL.

## Technology

| Area | Current choice |
| --- | --- |
| Language | Python 3.11+ |
| User interface | Tkinter and `ttk.Treeview` |
| Database | MySQL 8.x (`InnoDB`, `utf8mb4`) |
| Driver | `mysql-connector-python==9.4.0` (pooled) |
| Auth & Hashing | Standard library `hashlib.pbkdf2_hmac` (SHA-256) + `secrets` + `hmac` |
| Migrations & Testing | `database/migrate.py` + `unittest` + GitHub Actions CI (`mysql:8.0`) |

## Current execution flow

1. `app.py` configures logging (`config/logging_config.py`) and calls `ui.menu.run_menu()`.
2. `ui/menu.py` checks `AuthService.has_any_users()`, prompting either initial admin bootstrap or user sign-in (`LoginDialog`).
3. `EmployeeManagementUI` dispatches operations asynchronously on daemon threads via `EmployeeService`, scheduling UI updates back on the Tk event loop with `root.after()`.
4. `services/employee_service.py` enforces RBAC (`admin`/`editor`/`viewer`), validates inputs, and invokes `EmployeeRepository`.
5. `database/repository.py` runs parameterized SQL with `FOR UPDATE` optimistic locking (`Version`) and transactional `EmployeeAudit` logging via `DatabaseConnectionManager.cursor()`.

## Data model

The schema ([schema.sql](schema.sql)) defines four tables:

- `Employee`: `Id` (positive `INT` PK), `Name` (non-blank `VARCHAR(100)`), `Salary` (non-negative `DECIMAL(10, 2)`), `Version` (`INT`), `CreatedAt`, `UpdatedAt`, `DeletedAt`.
- `AppUser`: `Id`, `Username` (unique), `PasswordHash`, `Role` (`admin` / `editor` / `viewer`), `IsActive`, `CreatedAt`.
- `EmployeeAudit`: `AuditId`, `EmployeeId`, `Action` (`INSERT` / `UPDATE` / `DELETE` / `RESTORE`), `ActorUsername`, `OldName`, `OldSalary`, `NewName`, `NewSalary`, `ChangedAt`.
- `SchemaMigrations`: `Version` (PK), `AppliedAt`.

## Assumptions and boundaries

- Database credentials are provided via environment variables or a local `.env` file (never committed to Git).
- The desktop client connects directly to MySQL; for untrusted multi-workstation networks, placing `EmployeeService` / `AuthService` behind an HTTPS API service is the recommended next architectural boundary.
