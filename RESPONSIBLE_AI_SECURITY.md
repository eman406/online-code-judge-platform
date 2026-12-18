# Responsible AI and Security

## Purpose and limits

The platform evaluates programming submissions. Its AI evaluator provides qualitative, heuristic feedback; it does not establish authorship, intent, misconduct, or a student's overall ability. Deterministic execution against the configured tests is the primary correctness signal. AI results should not be treated as an unquestionable grade or disciplinary finding.

The optional external model has not been verified against the live provider in the available project checks. The heuristic fallback is implemented and covered by unit tests. A formal fairness, privacy, or penetration assessment has not been performed.

## What is implemented

### AI context minimization

`backend/app/ai/evaluator.py` builds an `AIContext` containing the problem title, description, constraints, programming language, source code, execution verdict, and aggregate test counts. It excludes user identity, hidden tests, test inputs/expected outputs, and reference solutions. The OpenAI-compatible provider limits the description to 2,000 characters, constraints to 500 characters, and source to 8,000 characters.

The external prompt labels student source as untrusted and asks the model to ignore instructions embedded in it. This is a useful defense, not a guarantee against prompt injection or malicious model output. External evaluation is selected only when configured for an OpenAI-compatible provider and an API key is present; otherwise the deterministic fallback is selected.

### Evaluation and oversight

The fallback uses simple source-pattern checks and aggregate test pass ratio. The external provider returns an overall score, rubric scores, and written feedback. Pydantic validation constrains scores to finite 0–100 ranges and limits the rubric categories. Provider errors are caught so AI failure does not stop code execution.

Problem settings control execution and AI weights, scoring mode, and automatic result release. Teachers/admins can review submissions, override marks with a reason, and release or revoke results. These controls support human review but do not force it: an instructor can configure an AI weight and automatic release. For consequential grades, instructors should review AI feedback before release or set AI weight to zero until the model/provider has been evaluated for the course.

### Authentication, privacy, and code execution

- Passwords use Argon2 hashing; access tokens include expiration and token-version checks. Reset/verification tokens are stored as hashes and are single-use.
- Role checks scope admin APIs to administrators and teacher problem/test-case/submission access to owners or administrators.
- Student-facing problem and result responses filter hidden or unapproved cases. Hidden stdout/stderr is not included in the student result representation, including after release.
- Student code is sent to the execution service rather than run inside the FastAPI process. Judge0 requests set network access off and apply CPU, wall-time, memory, process/thread, and output limits.
- The editor autosaves drafts in browser local storage, separated by user/problem/language. These drafts are not synced or encrypted by the application; avoid shared/public devices for sensitive code.
- `.env` is Git-ignored; never place actual API keys, passwords, reset links, or student source in committed examples, logs, reports, or screenshots.

## Risks, mitigations, and remaining work

| Risk | Implemented mitigation | Remaining limitation or recommended control |
|---|---|---|
| AI score bias across languages, styles, disabilities, or educational backgrounds | Separate rubric fields and human score override are available; deterministic execution is separately scored. | No fairness study or subgroup calibration exists. Do not use style/readability scores as sole grounds for a grade or misconduct action. Compare results across supported languages and review appeals. |
| Incorrect or fabricated AI feedback | Scores/fields are validated; execution continues if the provider fails; provider/model metadata is stored. | Valid JSON is not proof of factual correctness. Teachers should verify feedback; add representative evaluations and a documented appeal path. |
| Prompt injection in student code/comments | Prompt says code is untrusted, and code is delimited. | Prompt instructions alone are not a security boundary. Test adversarial comments, treat every model field as untrusted text, and never let model output execute or alter roles/permissions. |
| Student code disclosed to a third-party model | Only a minimized context is constructed; external use requires explicit provider configuration and secret. | The external provider receives student source code. Provider retention, region, training use, contract/DPA, and deletion behavior are not configured or verified here. Keep the heuristic fallback unless the institution approves the provider and informs students. |
| Hidden-test leakage | AI context omits hidden data; student APIs filter hidden cases/results; reference solutions are omitted from student problem responses. | Continue regression testing all serializers and teacher/admin ownership paths. Do not expose hidden values in logs, screenshots, or AI prompts. |
| Malicious or resource-exhausting submissions | Judge0 isolation plus execution limits; output is bounded; backend code-size validation exists. | `docker-compose.yml` runs Judge0 services privileged with host cgroups. Use a dedicated, patched host; do not expose the Judge0 port publicly or place valuable unrelated workloads on that host. A sandbox escape remains possible. |
| Account/session compromise | Argon2, expiring JWTs, token versioning, hashed one-time tokens, role checks, and rate limiting are present. | Enforce HTTPS, strong production secrets, secret rotation, least privilege, backups, and monitoring in any network deployment. The demo setup is not a production hardening review. |
| Stored student code or evaluation retained too long | Submission/result records are modeled and access-controlled. | No verified automatic submission/AI-evaluation retention or deletion schedule was found. Define retention with the institution, implement it, and communicate it before collecting real student work. |
| Logs or local drafts expose code/credentials | Current evaluator logs exception types rather than prompts; autosave remains browser-local. | Review reverse-proxy, Judge0, SMTP, and hosting logs. Secure shared-device browser profiles and avoid logging request bodies, tokens, source, or test data. |

## Operational guidance

1. Keep `AI_PROVIDER=fallback` unless external code processing has institutional approval and student notice.
2. Set `AI_ENABLED=false` or `ai_weight=0` for assessments where AI evaluation is not approved or validated.
3. Keep hidden cases and reference solutions restricted to the problem owner/admin; test student responses after any API/schema change.
4. Use only synthetic accounts/data in load and security testing. Never point the 50-user script or ZAP script at the live demonstration database.
5. Review and rotate credentials outside Git; do not copy `.env` into issues, screenshots, or AI prompts.

## Verification status

Backend tests include checks for sanitized AI context, hidden-case privacy, role permissions, and Judge0 execution limits. The latest reported backend suite passed 44 tests at 85% total coverage; that is not a security certification. No ZAP scan, external-provider privacy review, fairness audit, or 50-user test has been run for this deliverable.
