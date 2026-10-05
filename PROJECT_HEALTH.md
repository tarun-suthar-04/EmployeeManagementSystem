# Project Health

## Assessment: prototype / needs hardening

The core CRUD path is concise and understandable, but the project is not yet production-ready. It has a working-looking structure for a learning project, with significant gaps in secret management, packaging, automated testing, error handling, and maintainability.

| Area | Status | Notes |
| --- | --- | --- |
| Core CRUD | Partial | Functions exist for all four operations, but update/delete do not inspect affected rows. |
| UI | Partial | Form and table are implemented; UI starts as an import side effect and `run_menu()` only prints text. |
| Database schema | Improved | `schema.sql` is now the canonical setup file; previous schema setup lived in a misnamed test utility. |
| Security | At risk | Database credentials are in tracked source and no access control exists. |
| Tests | At risk | No automated assertions or test runner configuration were found. |
| Dependencies | At risk | No `requirements.txt`, lock file, or packaging metadata were found. |
| Documentation | Improved | README is brief; supporting project documentation has now been added. |
| Code quality | At risk | Naming is inconsistent with PEP 8, imports have side effects, and cleanup is not guarded by `finally`. |

## What to do next

1. Rotate the exposed database credential and move configuration to environment variables.
2. Add `requirements.txt` with a pinned or constrained `mysql-connector-python` dependency.
3. Refactor UI startup and split database operations from the entry point.
4. Add validation and clear feedback for invalid, duplicate, and missing employee IDs.
5. Implement automated unit tests with mocked database connections, plus an optional integration test database.
6. Add a CI workflow for linting, tests, and dependency/security scanning.

## Verification performed for this assessment

- Inspected all tracked Python source files, the README, and `.gitignore`.
- Confirmed that the repository currently has no uncommitted changes.
- Did not connect to a MySQL instance or execute destructive database operations.
