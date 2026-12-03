# Security Review

## Current risk summary

All major code-level vulnerabilities—plaintext credentials in source, missing application auth/RBAC, unvalidated input, unsafe error/resource handling, and CSV formula injection—have been remediated in the codebase. Two operational/deployment steps remain before enterprise rollout: rotating the historically committed MySQL password (and scrubbing Git history) and placing an HTTPS API layer in front of MySQL if used across untrusted client workstations.

| Finding | Status / Severity | Evidence & Resolution | Remaining action |
| --- | --- | --- | --- |
| Plaintext database secret in source | **Fixed in code, local DB & local history** | `config/settings.py` loads credentials from `os.environ`/`.env`; local Git history scrubbed with `git filter-repo`; old MySQL password rotated (`1045` verified). | Run `git push origin --force --all` (and `--tags`) to update GitHub remote history. |
| No application authentication or RBAC | **Fixed (app-level)** | `AuthService` uses PBKDF2-HMAC-SHA256 (`600,000` iterations, random salt, `hmac.compare_digest`), `admin`/`editor`/`viewer` RBAC, and admin user lifecycle controls. | For remote multi-user deployment, move auth & DB access behind an HTTPS API tier. |
| No audit trail or concurrency safety | **Fixed** | `EmployeeRepository` writes `INSERT`/`UPDATE`/`DELETE`/`RESTORE` entries to `EmployeeAudit`, enforces `Version` optimistic locking, and uses `DeletedAt` soft deletes. | None. |
| Resource cleanup not exception-safe | **Fixed** | `database/db_connection.py` uses `cursor()` context manager with `rollback()` on errors and `finally` closing cursor & connection. | None. |
| Input validation & SQL injection | **Fixed** | `services/employee_service.py` validates all inputs; `database/repository.py` uses `%s` bound params, escapes `LIKE` wildcards, and allowlists `ORDER BY` columns. | None. |
| Raw exception disclosure | **Fixed** | UI shows safe `AppError` messages; unexpected errors log details to `logs/app.log` and show a generic dialog. | Protect `logs/` directory permissions on host. |
| CSV formula injection | **Fixed** | `export_employees_csv()` prefixes leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'`. | None. |
| Database traffic encryption | **Supported** | `config/settings.py` supports `EMPLOYEE_DB_SSL_CA` and `EMPLOYEE_DB_SSL_VERIFY_CERT`. | Enforce TLS on remote MySQL servers. |
| Broad database permissions | **Fixed (least-privilege)** | `schema.sql` provides a DML-only `GRANT` template (`SELECT, INSERT, UPDATE, DELETE`); `employee_app` verified to block DDL (`1142`); `database/migrate.py` supports separate DDL credentials (`EMPLOYEE_MIGRATION_DB_USER`). | Keep DDL credentials out of runtime `.env`. |
