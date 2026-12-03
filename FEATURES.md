# Features

## Implemented

| Feature | How it works |
| --- | --- |
| User authentication & RBAC | Startup `LoginDialog` (or initial admin bootstrap when empty) authenticates against `AppUser` using PBKDF2-HMAC-SHA256 and enforces `admin`, `editor`, and `viewer` permissions. |
| Add employee | Validates `Id`, `Name`, and `Salary`, checks write permission, inserts into `Employee` (`Version=1`), and logs an `INSERT` row in `EmployeeAudit`. |
| Update employee | Validates inputs, checks write permission and `expected_version` (`ConcurrentModificationError` on stale edits), increments `Version`, and logs `UPDATE` in `EmployeeAudit`. |
| Delete & restore employee | Prompts via `messagebox.askyesno`, checks write permission and `expected_version`, soft-deletes (`DeletedAt`), logs `DELETE`, and allows restoring via `Deleted Records` (`RESTORE`). |
| User lifecycle management | Admins can open `Manage Users` to create accounts, change roles (`admin`/`editor`/`viewer`), toggle active status, and reset passwords (with self-lockout protection). |
| Search, sort & paginate | Supports ID/name search, clickable `ID`/`Name`/`Salary` column sorting via allowlisted SQL columns, and `Previous`/`Next` pagination (`25` per page). |
| Row selection | Clicking a row populates `Employee ID`, `Name`, `Salary`, and tracks row `Version` for optimistic locking. |
| CSV export | Exports matching records via `filedialog.asksaveasfilename` while neutralizing spreadsheet formula injection (`=`, `+`, `-`, `@`, tab, CR). |
| Audit trail viewer | `Audit Log` button opens a modal table showing actor, action, old/new values, and timestamps. |
| Responsive UI & pooling | Background worker threads prevent UI freezes; `MySQLConnectionPool` + environment config + rotating logging handle DB/error reliability. |

## User workflow

1. Configure `.env` from `.env.example` and initialize MySQL with [schema.sql](schema.sql) (or `python -m database.migrate`).
2. Start the application with `python app.py`.
3. Create the initial `admin` user on first launch (or sign in with an existing account).
4. Search, sort, paginate, add, update, delete, inspect audit history, or export CSV according to your role (`admin` / `editor` / `viewer`).

## Future enterprise extensions

- HTTPS REST API backend (e.g., FastAPI) for remote multi-workstation deployment without distributing DB credentials
- Department/role foreign-key tables and automated password reset / SSO (OIDC) integration
