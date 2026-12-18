# Online Code Judge Platform - Backend

FastAPI + PostgreSQL + Redis + Mailpit + Judge0 backend for the Online Code Judge Platform (university local demonstration project).

## Architecture Overview

- **API Server (`backend/app/main.py`)**: FastAPI REST API with Swagger docs at `http://127.0.0.1:8000/docs`.
- **Database**: PostgreSQL 16 via SQLAlchemy 2.0 and Alembic migrations (`backend/alembic/versions/`).
- **Queue & Worker**: Redis (`LPUSH`/`BRPOP`) + `python -m app.worker` (`backend/app/worker.py`) with DB fallback polling, atomic job claiming, and stale `RUNNING` recovery.
- **Code Execution Sandbox**: `Judge0ExecutionProvider` (`backend/app/services/execution/judge0_provider.py`) targeting Judge0 `1.13.1` (`mrkushalsm/judge0:latest` with `cgroup: host` in `docker-compose.yml`). Uses async submission + polling with `--enable-network=false`, CPU/wall-time/memory/process/output limits. Student code is **never** executed inside the FastAPI process.
- **Supported Languages**: `python`, `cpp`, `java`, `javascript`.
- **AI Evaluation**: Optional `AIProvider` (`backend/app/ai/`) supporting OpenAI-compatible JSON evaluation when `AI_PROVIDER=openai` and `AI_API_KEY` are configured; defaults to `heuristic_fallback` (`static-heuristic-v1`, `SafeFallbackAIProvider`) when no external AI key is provided. Hidden test cases and reference solutions are never sent to AI providers.
- **AI Test-Case Suggestions**: The owning teacher can request unsaved draft suggestions from `POST /problems/{problem_id}/test-case-suggestions` when AI is enabled and an OpenAI-compatible provider is configured. The request contains the teacher-supplied problem statement and constraints only; existing test cases are not read or sent. Suggestions are schema-validated and returned for teacher review. They are never automatically saved, approved, published, or shown to students. The deterministic fallback returns a clear unavailable response instead of inventing cases. AI-generated expected outputs are unverified until a teacher checks them.
- **Email Testing (Mailpit)**: SMTP notifications (account verification, password reset, graded submission alerts) routed to Mailpit (`SMTP_HOST`, `SMTP_PORT`, Web UI at `http://127.0.0.1:8025`).
- **Frontend**: React/Vite app is in `frontend/`; its API calls use the routes described above. Start it locally with `cd frontend; npm run dev` and open `http://localhost:5173`.
- **Editor Drafts**: Code drafts autosave in the current browser, separated by user, problem, and language. Drafts remain on that device and are not synced.

## Full Docker Compose Stack (Recommended)

Before starting the Judge0 profile, configure `JUDGE0_DB_PASSWORD` in your local, Git-ignored `.env` file. Start from `.env.example` only if you do not already have a `.env`; otherwise add the variable without overwriting your existing local settings. Replace the clearly fake example value with a unique, locally generated password. Never commit `.env` or put the real value in documentation or screenshots. Compose requires this variable and will stop with an error if it is absent.

The Judge0 server and worker run with `privileged: true` and host cgroups to support code execution in this local demonstration setup. This grants broad host access. The published API port is bound to `127.0.0.1`; keep that local-only binding, do not expose the Judge0 port or containers to the public internet, and do not use this configuration on a shared or production host.

```powershell
# Start all services including Judge0 (db, redis, mailpit, backend, worker, judge0-*)
docker compose --profile judge0 up -d --build

# Check running containers and API health
docker ps
curl http://127.0.0.1:8000/health

# Optional: Idempotent sample seed data (1 admin, 2 teachers, 10 students, 10 problems, 100 test cases)
docker exec codejudge-backend python -m app.db.seed
```

## Local Development (Without Full Docker Stack)

```powershell
# 1. Start PostgreSQL, Redis, and Mailpit
docker compose up -d db redis mailpit

# 2. Apply migrations & optionally seed
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed

# 3. Run API server and worker (in separate terminals)
.venv\Scripts\uvicorn.exe app.main:app --reload
.venv\Scripts\python.exe -m app.worker
```

## Testing & Quality Checks

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests --cov=app --cov-report=term
.\backend\.venv\Scripts\ruff.exe check backend\app backend\tests
npm --prefix frontend test
npm --prefix frontend run build
```

## Assignment evidence and security checks

- [AI Usage Log](AI_USAGE_LOG.md): evidence-based record of AI assistance and unknowns.
- [Responsible AI and Security](RESPONSIBLE_AI_SECURITY.md): implemented controls, limitations, and recommendations.
- [Test Case Documentation](TEST_CASE_DOCUMENTATION.md): public/hidden cases, ownership, approval, and scoring.
- [Security and Load Testing](SECURITY_TESTING.md): gated instructions for a 50-user read-only smoke and passive ZAP baseline. These are not run against the demo stack.
- [CI workflow](.github/workflows/ci.yml): on GitHub, runs backend Ruff/pytest with a 70% coverage gate and frontend tests/build using disposable CI services. It has not been executed by this local session.

See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the local walkthrough and demo account retrieval details. See [FINAL_STATUS_REPORT.md](FINAL_STATUS_REPORT.md) for verified results, remaining requirements, and limitations. The assignment document itself was not found in the checked repository/workspace, so its complete rubric could not be independently reconciled.
