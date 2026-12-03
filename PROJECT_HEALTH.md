# Project Health

## Assessment: hardened desktop application (operational & multi-workstation deployment steps remain)

All core application, security-in-code, concurrency, auditability, packaging, UX, migration, and automated testing gaps have been implemented and verified. Remaining items before broad multi-user rollout are operational (rotating the historically committed MySQL credential, scrubbing Git history, and optionally placing an HTTPS API server in front of MySQL so client workstations never hold DB credentials).

| Area | Status | Notes |
| --- | --- | --- |
| Core CRUD & Concurrency | Ready | `EmployeeRepository` enforces transactional `FOR UPDATE` optimistic locking (`Version`), `rowcount` checks, and `EmployeeAudit` logging. |
| Auth & RBAC | Ready | `AuthService` provides PBKDF2-HMAC-SHA256 auth and `admin`/`editor`/`viewer` roles; UI requires sign-in (or first-admin bootstrap). |
| UI | Ready | Side-effect-free `ui/menu.py` supports async DB calls, search, column sorting, pagination, row selection, delete confirmation, CSV export, and audit viewer. |
| Database schema & migrations | Ready | `schema.sql` and `migrations/` + `database/migrate.py` track schema changes via `SchemaMigrations`. |
| Security (code) | Ready | Env-based config, TLS support, input validation, formula-safe CSV export, allowlisted `ORDER BY`, safe UI errors, and structured logging. |
| Security (ops) | Action needed | Rotate the old `REDACTED_USER` MySQL password on the server and scrub Git history (`git filter-repo`); use an HTTPS API tier if distributing outside a trusted LAN. |
| Tests & CI | Ready | 37 unit tests pass offline; `tests/test_integration_mysql.py` and `.github/workflows/ci.yml` cover live MySQL 8.0 in CI. |
| Documentation | Updated | `BUILDLOG.md` and all `.md` files match the current implementation. |

## Remaining operational steps

1. Rotate the previously exposed `REDACTED_USER` MySQL credential on the database server and rewrite Git history if pushed (`git filter-repo`).
2. Untrack `.idea/` from Git (`git rm -r --cached .idea`) if IDE workspace files should stay local.
3. For untrusted/remote multi-user deployments, expose `EmployeeService` and `AuthService` behind an HTTPS API service (e.g., FastAPI) rather than connecting desktop clients directly to MySQL.

## Verification performed

- Ran `python -m compileall -q app.py config database models services ui tests` (exit code `0`).
- Ran `python -m unittest discover -s tests -v` (`38` tests discovered: `37` unit tests passed, `1` live-MySQL integration test skipped without `EMPLOYEE_TEST_MYSQL=1`).
- Did not connect to a live MySQL instance or launch a GUI display session locally.
