# Project Context

## Purpose

Employee Management System is a desktop CRUD application for maintaining a small set of employee records. It provides a Tkinter form for entering an employee ID, name, and salary, and persists the data in MySQL.

## Intended users

The current application fits a local administrator or small-team operator who needs to add, view, edit, and remove employee records from one workstation.

## Technology

| Area | Current choice |
| --- | --- |
| Language | Python |
| User interface | Tkinter and `ttk.Treeview` |
| Database | MySQL |
| Driver | `mysql-connector-python` |
| Test/setup utility | Python script in `tests/test_connection.py` |

## Current execution flow

1. `database/main.py` exposes employee data operations and, when run directly, imports `ui.menu`.
2. Importing `ui.menu` builds the Tkinter window, loads employee data, and starts the event loop.
3. UI button callbacks invoke the database functions.
4. The functions connect to MySQL, execute parameterized SQL, commit changes where appropriate, and close the connection.

## Data model

The application currently has one entity:

- `Employee`: `Id` (primary key), `Name` (required text), and `Salary` (required decimal amount).

The matching creation script is supplied in [schema.sql](schema.sql).

## Assumptions and boundaries

- The MySQL server is reachable from the same machine by default.
- There is no authentication or authorization in the desktop application.
- Employee fields are limited to the three columns above; there are no departments, roles, audit history, timestamps, or soft deletes.
- This repository is an application prototype rather than a production-ready personnel system.
