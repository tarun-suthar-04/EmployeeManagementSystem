# Architecture

## Current architecture

```text
Tkinter UI (ui/menu.py)
       |
       | Add / Update / Delete / Fetch callbacks
       v
Data operations (database/main.py)
       |
       | mysql.connector
       v
MySQL Employee table

Connection settings (config/db_config.py) ---> data operations
```

## Components

| Component | Responsibility |
| --- | --- |
| `ui/menu.py` | Builds the desktop form and table, captures user input, and shows messages. |
| `database/main.py` | Defines the four CRUD operations using SQL. It also acts as the current entry point. |
| `database/db_connection.py` | Creates a MySQL connection and reports connection failures. |
| `config/db_config.py` | Stores database connection configuration. |
| `tests/test_connection.py` | Contains a utility to create the `Employee` table; despite its name, it is not an automated test. |
| `schema.sql` | Canonical, idempotent database-schema setup script. |

## Important implementation observations

- `ui/menu.py` constructs the window and calls `root.mainloop()` during import. Importing a UI module should normally have no side effects; move startup into `run_menu()`.
- Running `database/main.py` directly then importing `database.main` from the UI can load the module under two names (`__main__` and `database.main`). Use a package entry point such as `python -m database.main`, or move CRUD code into a separate repository module.
- `database/main.py` owns both persistence functions and application startup, which mixes responsibilities.
- Database functions duplicate connection/cursor/commit/close handling. A repository/service layer or a small connection helper would make error handling consistent.

## Recommended target structure

```text
config/
  settings.py          # environment-based configuration
database/
  connection.py        # connection factory
  repository.py        # EmployeeRepository and SQL
models/
  employee.py          # employee data model
services/
  employee_service.py  # validation and business rules
ui/
  menu.py              # widgets and callbacks only
  app.py               # explicit UI startup
tests/
  test_repository.py
  test_service.py
schema.sql
```

This separation keeps the UI independent of SQL, places validation in one testable location, and makes the database implementation replaceable.
