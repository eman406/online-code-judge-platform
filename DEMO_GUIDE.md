# Demo guide

## Start the platform

1. Copy `.env.example` to `.env` if the local `.env` file has not already been configured. Set the database credentials and a strong `SECRET_KEY`; keep `.env` private.
2. Start Docker Desktop. If the services are already running, leave them up. Otherwise run `docker compose --profile judge0 up -d` from the repository root; Compose starts missing services without deleting the database volume.
3. Check `http://localhost:8000/health` for a healthy API response. Open `http://localhost:5173` for the Vite frontend (in a separate terminal, run `cd frontend; npm run dev` if it is not hosted by another service).
4. If demo users/problems are missing, run the idempotent seed command: `docker compose exec backend python -m app.db.seed`. It adds baseline data and does not reset the database. Do not run migrations down or remove volumes.

## Demo account retrieval

The seed creates `admin@codejudge.example.com`, `teacher1@codejudge.example.com`, `teacher2@codejudge.example.com`, and `student1@codejudge.example.com` through `student10@codejudge.example.com`. Teacher 2 owns problem 74. Existing accounts are not updated by rerunning the seed.

The existing teacher and student accounts were verified with the seed password (the `SEED_DEFAULT_PASSWORD` value, or the seed script's fallback if it is unset). The admin account's original password did not match that credential, so I used the app's password-reset flow and local Mailpit to reset only the admin account. The new random admin password is stored in the Git-ignored `.env` as `DEMO_ADMIN_PASSWORD`; it is not written to Git or this guide.

To copy the admin password without printing it in the terminal, run this in PowerShell from the project root:

```powershell
$line = Get-Content .env | Where-Object { $_ -like 'DEMO_ADMIN_PASSWORD=*' } | Select-Object -First 1
if (-not $line) { throw 'DEMO_ADMIN_PASSWORD is not set in .env' }
$line.Substring('DEMO_ADMIN_PASSWORD='.Length) | Set-Clipboard
'Admin demo password copied to clipboard.'
```

For teacher/student access, use the seed password configured locally for this demo. Keep the credential private and do not paste it into logs or reports.

## Suggested walkthrough

1. Sign in as `student1@codejudge.example.com`. Open the dashboard, browse published problems, and open **Longest Increasing Subsequence Length** (problem 74).
2. Select Python and enter this solution. Wait for the **Draft saved on this device** notice, then reload the page to show the draft is restored.

   ```python
   from bisect import bisect_left

   n = int(input())
   values = list(map(int, input().split()))
   tails = []
   for value in values:
       index = bisect_left(tails, value)
       if index == len(tails):
           tails.append(value)
       else:
           tails[index] = value
   print(len(tails))
   ```

3. Run the public samples. Both pass. Submit the code and open the result to show verdict, score, and released feedback.
4. Sign in as `teacher2@codejudge.example.com`. Open **Problem management**, select problem 74, review its cases, then open the submission to inspect source and feedback/release controls.
5. Sign in as `admin@codejudge.example.com` to show the admin dashboard and user management. Avoid deleting demo users during the walkthrough.

Submission 169 is an already completed, released AC example from live verification and appears in the seeded student's history.

## Troubleshooting

- If Docker commands cannot connect, start Docker Desktop and retry. Do not remove database volumes to troubleshoot.
- If login fails, confirm which password was set through `SEED_DEFAULT_PASSWORD`. The seed is idempotent and deliberately does not reset passwords for existing users.
- If submissions stay queued, check that the worker and Redis containers are healthy. If execution fails, check Judge0 server/worker health and the backend/worker logs.
- If the API reports unhealthy, check the PostgreSQL container and the configured database connection without sharing `.env` contents.
- Run samples use approved public test cases only. Hidden cases and their outputs are never shown to students.
- Editor drafts autosave on this device, keyed by account, problem, and language. They do not sync to another browser/device.

## Verified demo path

The running backend, worker, database, Redis, Judge0, and Mailpit were checked. The student, teacher, and admin logins and dashboards passed API checks. Problem 74 passed both public samples in Python, C++, and Java. One Python submission completed through the queue and worker, and the student/teacher result release and hidden-output protections were checked. The original source code that previously returned RE was not stored in the database, so that exact student code cannot be re-tested from this workspace.
