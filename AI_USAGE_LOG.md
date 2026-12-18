# AI Usage Log

## Scope and evidence

This log records AI usage that is supported by the available project conversation and repository state. The original PBL assignment document and a complete prompt/model audit export were not found in the repository/workspace. Prompt examples below are paraphrases of recorded requests, not verbatim prompts. Model IDs and exact token/cost totals are unknown and are not inferred.

## AI-assisted development

| Date/context | Tool | Purpose and example assistance | Human review and verification |
|---|---|---|---|
| 2026-12-17 to 2026-12-18, based on the conversation context | OpenAI Codex coding assistant | Audited the existing FastAPI/React repository; traced Judge0, queue, role, and hidden-test paths; added browser-local draft autosave and tests; added a Judge0 RE/stderr mapping regression test; corrected Ruff import ordering; prepared demo and status documentation. | The student/operator provided task direction and verified that Docker was running. Changes were checked with backend pytest/coverage, Ruff, frontend tests/build, live role APIs, public Judge0 cases, and a queued submission. The exact historical student code behind problem 74's former RE was not available, so no cause was asserted. A final student/teacher assessment of generated documentation and code remains appropriate. |
| 2026-12-18, this documentation/CI task | OpenAI Codex coding assistant | Inspected AI context and security controls, documented actual versus unverified protections, and prepared CI, load-smoke, and passive ZAP baseline artifacts. | Repository content and existing test/setup commands were inspected. Newly added CI and security scripts are configuration/artifacts only and have not been run against the live demo stack. |

These descriptions are based on available conversation records. They do not establish authorship of every pre-existing uncommitted backend or frontend file; those changes were already present when the relevant task began.

## AI functionality in the platform

The application includes a deterministic heuristic evaluator and an optional OpenAI-compatible evaluator. This is a product feature, not evidence that an external AI API was used during development. The verified report records no live external-provider evaluation. Whether the live demo used the fallback evaluator for a particular submission was not independently audited for this log.

When configured for an external provider, the evaluator sends a limited context containing problem title/description/constraints, language, student source code (truncated to 8,000 characters), execution verdict, and aggregate passed/total counts. It does not include account identity, hidden test data, expected outputs, or reference solutions. The configured endpoint/provider may still process student code; see [RESPONSIBLE_AI_SECURITY.md](RESPONSIBLE_AI_SECURITY.md).

## Unknowns and limitations

- No verbatim prompt archive, per-call model version, token count, or cost report is available in the repository.
- No evidence supports attributing all current uncommitted application files to an AI assistant or to a named teammate.
- The presence of other AI-enabled tools on the workstation is not evidence that they contributed to this repository; unverified tools are not listed as used.
- No configured external AI CI review is included. Sending pull-request diffs to a third-party model requires an approved provider, privacy/retention review, and explicit repository opt-in.
