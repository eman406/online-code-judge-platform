# Test Case Documentation

## Test-case model

Each case belongs to one problem and has input text, expected output text, a hidden/public flag, point value, order index, source, approval status, and optional explanation. API validation currently caps input and expected-output fields at 100,000 characters, explanation at 2,000 characters, points at 0–1,000, and order index at a non-negative integer. The application does not parse every problem's input format to prove that a case is semantically valid; teachers must validate that the input and expected output match the problem specification.

Approval states are `pending`, `approved`, and `rejected`. A teacher/admin review records reviewer and timestamp. Manually created cases are currently created as approved and attributed to the creating teacher/admin. The model has an `ai_generated` source value, but no AI test-case assistant endpoint/workflow was found; AI generation and automated verification are not claimed as available.

## Public and hidden cases

- **Public, approved cases** may be listed for students and are used by the Run Code/sample-run endpoint. The endpoint filters to approved cases with `is_hidden=false`; it does not execute hidden or unapproved cases.
- **Hidden, approved cases** are included in normal queued submissions. Students are not given their input or expected output. Teacher owners and admins may review them.
- **Pending/rejected cases** are withheld from students and excluded from the submission worker's approved-case query.
- Non-owner teachers receive only approved public cases for a published problem. The problem owner and admins can manage all cases for that problem.

These visibility rules are implemented in `backend/app/api/test_cases.py`, `backend/app/api/problems.py`, and `backend/app/api/submissions.py`; regression tests cover student leakage and ownership. They should be rerun after any schema/serializer or permissions change.

## Teacher workflow

1. A teacher creates or edits a problem and adds public and hidden cases, including the point values and order.
2. Review generated/pending cases before approving them. Confirm parsing, boundary behavior, expected output, and that the case is not a duplicate or contradictory.
3. Publish the problem only after the statement, samples, supported languages, limits, scoring mode, and approved cases are ready.
4. Use the submission review view to inspect source and per-case results. Release or revoke result visibility, and use a reason when overriding a mark.

Ownership checks restrict teachers to their own problems/submissions. Administrators can manage all users and problems. Automated tests cover create/update/review/publish ownership, hidden-case privacy, release, scoring, and permission failures. A full browser-based teacher authoring session was not recorded for the latest demo check.

## Student workflow and result visibility

1. Students see published problems and public approved samples only.
2. **Run samples** executes the submitted editor code against public approved cases and returns sample input/expected/actual output and diagnostics.
3. **Submit** queues the code for evaluation against all approved cases. The worker records per-case results and an overall verdict/score.
4. Before release, student result details are masked. After release, students can view their own verdict and permitted feedback. Hidden case rows may be represented in aggregate, but hidden inputs, expected outputs, actual outputs, and error output must remain absent/null in student responses. Teachers/admins can inspect full case results.

The editor's local autosave is browser-local and is not a test-case or server-side draft feature.

## Scoring

For `partial` scoring, the execution score is the sum of points for passed cases divided by the total case points, multiplied by the problem maximum. If total points are zero, the service falls back to an equal per-case ratio. For `all_or_nothing`, all evaluated cases must pass to earn the maximum execution score; otherwise execution score is zero.

If AI scoring is enabled and an AI score is available, the configured execution/AI weights combine those components. A teacher/admin override takes precedence and is clamped to the problem's maximum. AI scores are heuristic/advisory and should receive human review; see [RESPONSIBLE_AI_SECURITY.md](RESPONSIBLE_AI_SECURITY.md).

## Safe examples

The published **Longest Increasing Subsequence Length** problem has public examples such as the sequence `10 9 2 5 3 7` (expected length `3`) and a decreasing sequence with expected length `1`. The published **Sum of Two Integers** problem has a public sample using `3 5` and expected output `8`. These are public examples only. This document intentionally includes no hidden input, expected output, or hidden-case-specific solution detail.

## Implemented versus unverified

Implemented: role/ownership checks; approval status; public-run filtering; worker filtering to approved cases; partial/all-or-nothing scoring; result release controls; hidden-output-safe student serialization; immutable visibility/point/order snapshots for historical results after a test case is deleted.

Not established by the current verification: automated semantic input/output validation; a working AI test-case assistant; a complete teacher browser walkthrough; formal mutation testing or property-based testing; and whether every manually authored test suite is sufficient to prove problem correctness. Teachers should validate each case against the statement and use representative boundary cases without sharing hidden values with students.
