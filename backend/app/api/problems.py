import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.provider import (
    AIProviderResponseError,
    AIProviderUnavailableError,
    get_ai_provider,
)
from app.ai.schemas import TestCaseSuggestionSet
from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    Problem,
    ProblemDifficulty,
    Submission,
    TestCase,
    TestCaseApprovalStatus,
    User,
    UserRole,
)
from app.schemas.problem import (
    PaginatedProblemsResponse,
    ProblemCreate,
    ProblemStudentDetailResponse,
    ProblemSummaryResponse,
    ProblemTeacherDetailResponse,
    ProblemUpdate,
)
from app.schemas.test_case import (
    TestCaseSuggestionRequest,
    TestCaseSuggestionResponse,
)

router = APIRouter(prefix="/problems", tags=["Problems"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
TeacherOrAdmin = Annotated[
    User, Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))
]
TeacherOnly = Annotated[User, Depends(require_roles(UserRole.TEACHER))]


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.strip().lower()).strip("-")
    return slug or "problem"


def _ensure_unique_slug(db: Session, base_slug: str) -> str:
    candidate = base_slug[:210]
    counter = 1
    while db.query(Problem.id).filter(Problem.slug == candidate).first():
        candidate = f"{base_slug[:200]}-{counter}"
        counter += 1
    return candidate


def _get_problem_or_404(db: Session, problem_id: int) -> Problem:
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )
    return problem


def _assert_can_manage_problem(problem: Problem, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.TEACHER and problem.created_by == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to manage this problem",
    )


def _get_public_approved_test_cases(db: Session, problem_id: int) -> list[TestCase]:
    return (
        db.query(TestCase)
        .filter(
            TestCase.problem_id == problem_id,
            TestCase.is_hidden.is_(False),
            TestCase.approval_status == TestCaseApprovalStatus.APPROVED,
        )
        .order_by(TestCase.order_index, TestCase.id)
        .all()
    )


@router.post(
    "/{problem_id}/test-case-suggestions",
    response_model=list[TestCaseSuggestionResponse],
)
def suggest_test_cases(
    problem_id: int,
    payload: TestCaseSuggestionRequest,
    db: DbSession,
    current_user: TeacherOnly,
) -> list[TestCaseSuggestionResponse]:
    """Return validated, unsaved suggestions for the owning teacher to review."""
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI test-case suggestions are disabled",
        )

    try:
        raw_suggestions = get_ai_provider().suggest_test_cases(
            problem_statement=payload.problem_statement,
            constraints=payload.constraints,
            count=payload.count,
        )
        validated = TestCaseSuggestionSet.model_validate(raw_suggestions)
        if len(validated.suggestions) != payload.count:
            raise AIProviderResponseError(
                "AI provider returned an unexpected number of suggestions"
            )
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI test-case suggestions are currently unavailable",
        ) from exc
    except (AIProviderResponseError, ValidationError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI provider returned malformed test-case suggestions",
        ) from exc

    return [
        TestCaseSuggestionResponse.model_validate(suggestion.model_dump())
        for suggestion in validated.suggestions
    ]


@router.post(
    "/",
    response_model=ProblemTeacherDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_problem(
    payload: ProblemCreate,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    if payload.slug:
        existing = db.query(Problem.id).filter(Problem.slug == payload.slug).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A problem with this slug already exists",
            )
        slug = payload.slug
    else:
        slug = _ensure_unique_slug(db, _slugify(payload.title))

    problem = Problem(
        title=payload.title.strip(),
        slug=slug,
        description=payload.description,
        difficulty=payload.difficulty,
        constraints=payload.constraints,
        input_format=payload.input_format,
        output_format=payload.output_format,
        examples=[ex.model_dump() for ex in payload.examples],
        time_limit_ms=payload.time_limit_ms,
        memory_limit_kb=payload.memory_limit_kb,
        output_limit_kb=payload.output_limit_kb,
        max_score=payload.max_score,
        scoring_mode=payload.scoring_mode,
        execution_weight=payload.execution_weight,
        ai_weight=payload.ai_weight,
        auto_release_results=payload.auto_release_results,
        supported_languages=[lang.value for lang in payload.supported_languages],
        starter_code=payload.starter_code,
        reference_solutions=payload.reference_solutions,
        is_published=payload.is_published,
        created_by=current_user.id,
    )
    db.add(problem)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A problem with this slug already exists",
        )
    db.refresh(problem)

    return ProblemTeacherDetailResponse(
        **ProblemSummaryResponse.model_validate(problem).model_dump(),
        description=problem.description,
        constraints=problem.constraints,
        input_format=problem.input_format,
        output_format=problem.output_format,
        examples=problem.examples,
        output_limit_kb=problem.output_limit_kb,
        execution_weight=problem.execution_weight,
        ai_weight=problem.ai_weight,
        auto_release_results=problem.auto_release_results,
        starter_code=problem.starter_code,
        public_test_cases=[],
        reference_solutions=problem.reference_solutions,
        total_test_cases=0,
        hidden_test_cases_count=0,
    )


@router.get("/", response_model=PaginatedProblemsResponse)
def list_problems(
    db: DbSession,
    current_user: CurrentUser,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    difficulty: Annotated[ProblemDifficulty | None, Query()] = None,
    is_published: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    mine: Annotated[bool, Query()] = False,
):
    query = db.query(Problem).filter(Problem.is_archived.is_(False))

    if current_user.role == UserRole.STUDENT:
        query = query.filter(Problem.is_published.is_(True))
    elif current_user.role == UserRole.TEACHER:
        if mine:
            query = query.filter(Problem.created_by == current_user.id)
        else:
            query = query.filter(
                or_(
                    Problem.is_published.is_(True),
                    Problem.created_by == current_user.id,
                )
            )
        if is_published is not None:
            query = query.filter(Problem.is_published.is_(is_published))
    else:
        if mine:
            query = query.filter(Problem.created_by == current_user.id)
        if is_published is not None:
            query = query.filter(Problem.is_published.is_(is_published))

    if difficulty is not None:
        query = query.filter(Problem.difficulty == difficulty)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Problem.title.ilike(term), Problem.slug.ilike(term))
        )

    total = query.count()
    items = query.order_by(Problem.id.desc()).offset(skip).limit(limit).all()

    return PaginatedProblemsResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{problem_id}",
    response_model=ProblemTeacherDetailResponse | ProblemStudentDetailResponse,
)
def get_problem(
    problem_id: int,
    db: DbSession,
    current_user: CurrentUser,
):
    problem = _get_problem_or_404(db, problem_id)

    is_owner_or_admin = current_user.role == UserRole.ADMIN or (
        current_user.role == UserRole.TEACHER and problem.created_by == current_user.id
    )

    if (problem.is_archived or not problem.is_published) and not is_owner_or_admin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found",
        )

    public_cases = _get_public_approved_test_cases(db, problem.id)

    if is_owner_or_admin:
        total_cases = (
            db.query(TestCase).filter(TestCase.problem_id == problem.id).count()
        )
        hidden_cases = (
            db.query(TestCase)
            .filter(TestCase.problem_id == problem.id, TestCase.is_hidden.is_(True))
            .count()
        )
        return ProblemTeacherDetailResponse(
            **ProblemSummaryResponse.model_validate(problem).model_dump(),
            description=problem.description,
            constraints=problem.constraints,
            input_format=problem.input_format,
            output_format=problem.output_format,
            examples=problem.examples,
            output_limit_kb=problem.output_limit_kb,
            execution_weight=problem.execution_weight,
            ai_weight=problem.ai_weight,
            auto_release_results=problem.auto_release_results,
            starter_code=problem.starter_code,
            public_test_cases=public_cases,
            reference_solutions=problem.reference_solutions,
            total_test_cases=total_cases,
            hidden_test_cases_count=hidden_cases,
        )

    return ProblemStudentDetailResponse(
        **ProblemSummaryResponse.model_validate(problem).model_dump(),
        description=problem.description,
        constraints=problem.constraints,
        input_format=problem.input_format,
        output_format=problem.output_format,
        examples=problem.examples,
        output_limit_kb=problem.output_limit_kb,
        execution_weight=problem.execution_weight,
        ai_weight=problem.ai_weight,
        auto_release_results=problem.auto_release_results,
        starter_code=problem.starter_code,
        public_test_cases=public_cases,
    )


@router.put("/{problem_id}", response_model=ProblemTeacherDetailResponse)
def update_problem(
    problem_id: int,
    payload: ProblemUpdate,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    updates = payload.model_dump(exclude_unset=True)
    new_exec_w = updates.get("execution_weight", problem.execution_weight)
    new_ai_w = updates.get("ai_weight", problem.ai_weight)
    if (new_exec_w + new_ai_w) <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="execution_weight + ai_weight must be greater than 0",
        )

    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()
    if "examples" in updates and updates["examples"] is not None:
        updates["examples"] = [
            ex.model_dump() if hasattr(ex, "model_dump") else ex
            for ex in updates["examples"]
        ]
    if (
        "supported_languages" in updates
        and updates["supported_languages"] is not None
    ):
        updates["supported_languages"] = [
            lang.value if hasattr(lang, "value") else lang
            for lang in updates["supported_languages"]
        ]

    for field_name, field_value in updates.items():
        setattr(problem, field_name, field_value)

    db.commit()
    db.refresh(problem)

    public_cases = _get_public_approved_test_cases(db, problem.id)
    total_cases = db.query(TestCase).filter(TestCase.problem_id == problem.id).count()
    hidden_cases = (
        db.query(TestCase)
        .filter(TestCase.problem_id == problem.id, TestCase.is_hidden.is_(True))
        .count()
    )
    return ProblemTeacherDetailResponse(
        **ProblemSummaryResponse.model_validate(problem).model_dump(),
        description=problem.description,
        constraints=problem.constraints,
        input_format=problem.input_format,
        output_format=problem.output_format,
        examples=problem.examples,
        output_limit_kb=problem.output_limit_kb,
        execution_weight=problem.execution_weight,
        ai_weight=problem.ai_weight,
        auto_release_results=problem.auto_release_results,
        starter_code=problem.starter_code,
        public_test_cases=public_cases,
        reference_solutions=problem.reference_solutions,
        total_test_cases=total_cases,
        hidden_test_cases_count=hidden_cases,
    )


@router.delete("/{problem_id}")
def delete_problem(
    problem_id: int,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    has_submissions = (
        db.query(Submission.id)
        .filter(Submission.problem_id == problem.id)
        .first()
        is not None
    )
    if has_submissions:
        problem.is_archived = True
        problem.is_published = False
        db.commit()
        return {
            "message": "Problem archived to preserve historical submissions",
            "problem_id": problem_id,
            "archived": True,
        }

    db.delete(problem)
    db.commit()
    return {
        "message": "Problem deleted successfully",
        "problem_id": problem_id,
        "archived": False,
    }


@router.post("/{problem_id}/publish", response_model=ProblemSummaryResponse)
def publish_problem(
    problem_id: int,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    problem.is_published = True
    db.commit()
    db.refresh(problem)
    return problem


@router.post("/{problem_id}/unpublish", response_model=ProblemSummaryResponse)
def unpublish_problem(
    problem_id: int,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    problem.is_published = False
    db.commit()
    db.refresh(problem)
    return problem
