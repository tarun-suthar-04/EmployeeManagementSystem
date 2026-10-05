# Security Review

## Current risk summary

This project should not be deployed with its current configuration. The most urgent issue is a live-looking MySQL username and password committed in `config/db_config.py`.

| Finding | Severity | Evidence | Recommended action |
| --- | --- | --- | --- |
| Plaintext database secret in source | Critical | `config/db_config.py` contains `user` and `password` values. | Rotate the exposed password immediately; remove it from Git history if it was pushed; load secrets from environment variables or a secret manager. |
| Broad/unknown database permissions | High | The configured account is used directly by the desktop client. | Create a dedicated application account with only `SELECT`, `INSERT`, `UPDATE`, and `DELETE` on `employee_db.Employee`. |
| No application authentication or authorization | High | Any local user able to run the app can change payroll-related data. | Require authenticated users and restrict write/delete actions by role. |
| Raw exception disclosure | Medium | UI displays `str(e)` in message boxes. | Log technical details securely; show users a safe, actionable generic message. |
| Permanent deletion without confirmation or audit | Medium | Delete executes immediately and has no audit record. | Require confirmation; add audit logging or a soft-delete policy. |
| Input validation is minimal | Medium | Numeric conversion occurs, but name and salary rules are not enforced. | Reject blank/oversized names, non-positive or unreasonable salary values, and duplicate IDs with clear messages. |
| Database traffic may be unencrypted | Medium | No TLS options are set in `DB_CONFIG`. | Require TLS for remote MySQL connections; keep the server non-public if local-only. |
| Resource cleanup is not exception-safe | Low | CRUD functions close resources only on the success path. | Use context managers or `try`/`finally` to close cursor and connection reliably. |

## Existing positive control

The INSERT, UPDATE, and DELETE operations use parameterized queries. This is the correct protection against SQL injection for the values supplied by the form. Continue using bound parameters; do not interpolate user input into SQL strings.

## Baseline configuration approach

Keep secrets outside source control, for example in local environment variables:

```powershell
$env:EMPLOYEE_DB_HOST = 'localhost'
$env:EMPLOYEE_DB_USER = 'employee_app'
$env:EMPLOYEE_DB_PASSWORD = 'use-a-secret-manager-in-production'
$env:EMPLOYEE_DB_NAME = 'employee_db'
```

Then construct `DB_CONFIG` from `os.environ` and fail clearly if a required value is missing. Keep `.env` ignored, provide only a credential-free `.env.example`, and never include real passwords in screenshots, issues, or documentation.

## Priority remediation plan

1. Rotate the committed password and replace it with environment-based configuration.
2. Use a least-privilege database account and restrict network exposure.
3. Add authentication/authorization before treating the application as a shared tool.
4. Add validation, confirmation, safe error handling, and auditability.
5. Add automated security/dependency checks to the development workflow.
