import uuid

from app.ai.provider import (
    AIProvider,
    AIProviderUnavailableError,
    SafeFallbackAIProvider,
)
from app.ai.schemas import TestCaseSuggestionSet
from app.api import problems as problems_api
from app.models import TestCase, TestCaseApprovalStatus, UserRole
from tests.conftest import auth_headers_for


class StubSuggestionProvider(AIProvider):
    provider_name = "test"
    model_name = "test-model"

    def __init__(self, response):
        self.response = response
        self.received = None

    def evaluate(self, context):
        raise NotImplementedError

    def suggest_test_cases(self, *, problem_statement, constraints, count):
        self.received = (problem_statement, constraints, count)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _make_problem(client, teacher):
    suffix = uuid.uuid4().hex[:8]
    response = client.post(
        "/problems/",
        headers=auth_headers_for(teacher),
        json={
            "title": f"Suggestion Problem {suffix}",
            "slug": f"suggestion-problem-{suffix}",
            "description": "Read values and calculate the requested result.",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _suggestion_payload():
    return {
        "suggestions": [
            {
                "input_data": "2 3",
                "expected_output": "5",
                "rationale": "A basic positive input case.",
            },
            {
                "input_data": "0 -4",
                "expected_output": "-4",
                "rationale": "Includes zero and a negative value.",
            },
        ]
    }


def test_teacher_gets_valid_unsaved_suggestions_without_hidden_data(
    client, db_session, teacher_user, monkeypatch
):
    problem_id = _make_problem(client, teacher_user)
    hidden_marker = f"DO_NOT_SEND_{uuid.uuid4().hex}"
    db_session.add(
        TestCase(
            problem_id=problem_id,
            input_data=hidden_marker,
            expected_output="hidden-output",
            is_hidden=True,
            approval_status=TestCaseApprovalStatus.APPROVED,
        )
    )
    db_session.commit()
    original_case_count = (
        db_session.query(TestCase).filter(TestCase.problem_id == problem_id).count()
    )
    provider = StubSuggestionProvider(TestCaseSuggestionSet.model_validate(_suggestion_payload()))
    monkeypatch.setattr(problems_api, "get_ai_provider", lambda: provider)

    response = client.post(
        f"/problems/{problem_id}/test-case-suggestions",
        headers=auth_headers_for(teacher_user),
        json={
            "problem_statement": "Read two integers and return their sum.",
            "constraints": "-100 <= values <= 100",
            "count": 2,
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["input_data"] == "2 3"
    assert provider.received == (
        "Read two integers and return their sum.",
        "-100 <= values <= 100",
        2,
    )
    assert hidden_marker not in repr(provider.received)
    assert (
        db_session.query(TestCase).filter(TestCase.problem_id == problem_id).count()
        == original_case_count
    )


def test_only_owning_teacher_can_request_suggestions(
    client, teacher_user, student_user, admin_user, create_user, monkeypatch
):
    problem_id = _make_problem(client, teacher_user)
    other_teacher = create_user(role=UserRole.TEACHER)
    provider = StubSuggestionProvider(TestCaseSuggestionSet.model_validate(_suggestion_payload()))
    monkeypatch.setattr(problems_api, "get_ai_provider", lambda: provider)
    payload = {"problem_statement": "Read two integers and return their sum."}

    for user in (student_user, admin_user, other_teacher):
        response = client.post(
            f"/problems/{problem_id}/test-case-suggestions",
            headers=auth_headers_for(user),
            json=payload,
        )
        assert response.status_code == 403

    assert provider.received is None


def test_malformed_ai_suggestions_are_rejected(client, teacher_user, monkeypatch):
    problem_id = _make_problem(client, teacher_user)
    malformed = {"suggestions": [{"input_data": "", "expected_output": "1"}]}
    provider = StubSuggestionProvider(malformed)
    monkeypatch.setattr(problems_api, "get_ai_provider", lambda: provider)

    response = client.post(
        f"/problems/{problem_id}/test-case-suggestions",
        headers=auth_headers_for(teacher_user),
        json={"problem_statement": "Return one value for each provided input."},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "AI provider returned malformed test-case suggestions"


def test_unexpected_suggestion_count_is_rejected(client, teacher_user, monkeypatch):
    problem_id = _make_problem(client, teacher_user)
    provider = StubSuggestionProvider(
        TestCaseSuggestionSet.model_validate(_suggestion_payload())
    )
    monkeypatch.setattr(problems_api, "get_ai_provider", lambda: provider)

    response = client.post(
        f"/problems/{problem_id}/test-case-suggestions",
        headers=auth_headers_for(teacher_user),
        json={
            "problem_statement": "Read two integers and return their sum.",
            "count": 1,
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "AI provider returned malformed test-case suggestions"


def test_unavailable_ai_provider_returns_clear_error(client, teacher_user, monkeypatch):
    problem_id = _make_problem(client, teacher_user)
    provider = StubSuggestionProvider(
        AIProviderUnavailableError("provider not configured")
    )
    monkeypatch.setattr(problems_api, "get_ai_provider", lambda: provider)

    response = client.post(
        f"/problems/{problem_id}/test-case-suggestions",
        headers=auth_headers_for(teacher_user),
        json={"problem_statement": "Return one value for each provided input."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "AI test-case suggestions are currently unavailable"


def test_heuristic_fallback_does_not_invent_test_cases():
    try:
        SafeFallbackAIProvider().suggest_test_cases(
            problem_statement="Calculate a sum", constraints=None, count=3
        )
    except AIProviderUnavailableError as exc:
        assert "requires a configured external AI provider" in str(exc)
    else:
        raise AssertionError("fallback must not return fabricated suggestions")
