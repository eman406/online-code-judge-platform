# Security and Load Testing (Manual, Isolated Environment Only)

These checks are not part of the default CI because they require a separately provisioned test target. Do not run them against the live demo stack or a database containing student/submission data.

## 50-user read-only workflow smoke

`tools/load_test.py` simulates 50 independent student logins, then requests each student's dashboard, problem list, and own submission list. It submits no code, creates no users, and never prints passwords or bearer tokens. Authentication will still touch normal login/rate-limit handling, so use 50 disposable accounts on a dedicated isolated test database and Redis instance.

Prepare a private CSV outside the repository with exactly 50 distinct test accounts:

```csv
email,password
student01@example.invalid,replace-with-test-secret
student02@example.invalid,replace-with-test-secret
```

The example shows only the file shape; create all 50 rows and use unique passwords locally. Do not commit the populated file. Default target validation permits loopback/`host.docker.internal`; remote targets require the explicit `--allow-remote-nonproduction` flag and must be an isolated non-production deployment.

Example (only against a separate disposable stack):

```powershell
python tools/load_test.py --base-url http://localhost:8000 --users-csv C:\private\ocjp-load-users.csv --confirm-isolated-test-environment
```

The script was not run for this deliverable. The current demo database and stack were deliberately excluded.

## OWASP ZAP baseline

`tools/run_zap_baseline.ps1` runs the official ZAP Docker baseline against an explicitly supplied target and requires `-ConfirmIsolatedTestTarget`. It writes reports under the current user's temporary directory, not the repository. A loopback URL is translated to `host.docker.internal` for the ZAP container. The scan is unauthenticated; it cannot assess role-specific authorization or replace a full security review.

Example (only against a separate disposable stack):

```powershell
.\tools\run_zap_baseline.ps1 -TargetUrl http://localhost:8000 -ConfirmIsolatedTestTarget
```

The baseline scan crawls and passively analyzes the target; it is not a full penetration test. See [OWASP ZAP baseline scan documentation](https://www.zaproxy.org/docs/docker/baseline-scan/). The scan was not run for this deliverable.

## CI and optional AI review

The GitHub Actions workflow runs the application test suite and build, not ZAP or load tests. No AI-assisted diff review job was added: an API secret would protect the key but would not address sending private student/project source to an external model, provider retention, or prompt-injection risks. Enable one only after selecting and approving a provider, setting repository secrets, defining data handling, and making it a separate non-blocking opt-in.
