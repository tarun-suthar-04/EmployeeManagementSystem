# Features

## Implemented

| Feature | How it works |
| --- | --- |
| Add employee | Inserts `Id`, `Name`, and `Salary` into `Employee`. |
| Update employee | Updates an existing employee's name and salary by ID. |
| Delete employee | Permanently deletes an employee by ID. |
| View employees | Loads all rows into a Tkinter `Treeview`. |
| Clear form | Clears the three entry fields. |
| Database connection | Uses MySQL Connector/Python and a central `DB_CONFIG` dictionary. |
| Parameterized writes | Insert, update, and delete statements use `%s` placeholders and bound values. |

## User workflow

1. Start the application with `python database/main.py`.
2. Enter an integer employee ID, a name, and a numeric salary.
3. Select **Add Employee**, **Update Employee**, or **Delete Employee**.
4. The table refreshes after a successful mutation.

## Current limitations

- The UI does not provide search, sorting controls, pagination, row selection-to-edit, or export.
- Update and delete do not indicate when an ID does not exist.
- All database and validation errors are displayed directly to the user.
- `FetchRecords()` uses `SELECT *` without a deterministic order.
- There is no user login, role model, audit log, or recovery workflow.

## Sensible next features

- Search/filter by employee ID or name, with sorting.
- Select a row to populate the form before editing.
- Validate blank names, salary range, and duplicate IDs before database calls.
- Confirm destructive deletes and display affected-record feedback.
- Add created/updated timestamps and an audit trail.
