# Security Review

## Current risk summary

All major code-level vulnerabilities—plaintext credentials in source, missing application auth/RBAC, unvalidated input, unsafe error/resource handling, and CSV formula injection—have been remediated in the codebase. Two operational/deployment steps remain before enterprise rollout: rotating the historically committed MySQL password (and scrubbing Git history) and placing an HTTPS API layer in front of MySQL if used across untrusted client workstations.

| Finding | Status / Severity | Evidence & Resolution | Remaining action |
| --- | --- | --- | --- |
| Plaintext database secret in source | **Fixed in code / Ops open** | `config/db_config.py` and `config/settings.py` load credentials from `os.environ` / `.env` (`.env.example` provided). | Rotate the old `REDACTED_USER` password in MySQL and purge it from Git history (`git filter-repo`). |
| No application authentication or RBAC | **Fixed (app-level)** | `AuthService` hashes passwords with PBKDF2-HMAC-SHA256 (`600,000` iterations, random salt, `hmac.compare_digest`) and enforces `admin`/`editor`/`viewer` roles. | For remote multi-user deployment, move auth & DB access behind an HTTPS API tier. |
| No audit trail or concurrency safety | **Fixed** | `EmployeeRepository` writes `INSERT`/`UPDATE`/`DELETE` entries with actor username to `EmployeeAudit` and uses `Version` optimistic locking. | Add user-management password-reset/disable UI if needed. |
| Resource cleanup not exception-safe | **Fixed** | `database/db_connection.py` uses `cursor()` context manager with `rollback()` on errors and `finally` closing cursor & connection. | None. |
| Input validation & SQL injection | **Fixed** | `services/employee_service.py` validates all inputs; `database/repository.py` uses `%s` bound params, escapes `LIKE` wildcards, and allowlists `ORDER BY` columns. | None. |
| Raw exception disclosure | **Fixed** | UI shows safe `AppError` messages; unexpected errors log details to `logs/app.log` and show a generic dialog. | Protect `logs/` directory permissions on host. |
| CSV formula injection | **Fixed** | `export_employees_csv()` prefixes leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'`. | None. |
| Database traffic encryption | **Supported** | `config/settings.py` supports `EMPLOYEE_DB_SSL_CA` and `EMPLOYEE_DB_SSL_VERIFY_CERT`. | Enforce TLS on remote MySQL servers. |
| Broad database permissions | **Template provided** | `schema.sql` provides a least-privilege `GRANT` template for `employee_app`. | Provision dedicated `employee_app` account on MySQL host. |
