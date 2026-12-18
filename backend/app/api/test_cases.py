from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.api.problems import _assert_can_manage_problem, _get_problem_or_404
from app.db.session import get_db
from app.models import (
    TestCase,
    TestCaseApprovalStatus,
    TestCaseSource,
    User,
    UserRole,
)
from app.schemas.test_case import (
    TestCaseCreate,
    TestCasePublicResponse,
    TestCaseReviewRequest,
    TestCaseTeacherResponse,
    TestCaseUpdate,
)

router = APIRouter(tags=["Test Cases"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
TeacherOrAdmin = Annotated[
    User, Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))
]


def _get_test_case_or_404(db: Session, test_case_id: int) -> TestCase:
    test_case = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found",
        )
    return test_case


@router.get(
    "/problems/{problem_id}/test-cases",
    response_model=list[TestCaseTeacherResponse] | list[TestCasePublicResponse],
)
def list_problem_test_cases(
    problem_id: int,
    db: DbSession,
    current_user: CurrentUser,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    is_hidden: Annotated[bool | None, Query()] = None,
    approval_status: Annotated[TestCaseApprovalStatus | None, Query()] = None,
):
    problem = _get_problem_or_404(db, problem_id)
    is_owner_or_admin = current_user.role == UserRole.ADMIN or (
        current_user.role == UserRole.TEACHER and problem.created_by == current_user.id
    )

    if not is_owner_or_admin:
        if not problem.is_published:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Problem not found",
            )
        # Non-owners (students and other teachers) NEVER receive hidden or unapproved cases.
        public_cases = (
            db.query(TestCase)
            .filter(
                TestCase.problem_id == problem.id,
                TestCase.is_hidden.is_(False),
                TestCase.approval_status == TestCaseApprovalStatus.APPROVED,
            )
            .order_by(TestCase.order_index, TestCase.id)
            .offset(skip)
            .limit(limit)
            .all()
        )
        return [TestCasePublicResponse.model_validate(tc) for tc in public_cases]

    query = db.query(TestCase).filter(TestCase.problem_id == problem.id)
    if is_hidden is not None:
        query = query.filter(TestCase.is_hidden.is_(is_hidden))
    if approval_status is not None:
        query = query.filter(TestCase.approval_status == approval_status)

    cases = (
        query.order_by(TestCase.order_index, TestCase.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [TestCaseTeacherResponse.model_validate(tc) for tc in cases]


@router.post(
    "/problems/{problem_id}/test-cases",
    response_model=TestCaseTeacherResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_test_case(
    problem_id: int,
    payload: TestCaseCreate,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    problem = _get_problem_or_404(db, problem_id)
    _assert_can_manage_problem(problem, current_user)

    test_case = TestCase(
        problem_id=problem.id,
        input_data=payload.input_data,
        expected_output=payload.expected_output,
        is_hidden=payload.is_hidden,
        points=payload.points,
        order_index=payload.order_index,
        source=TestCaseSource.MANUAL,
        approval_status=TestCaseApprovalStatus.APPROVED,
        reviewed_by=current_user.id,
        reviewed_at=datetime.now(UTC),
        explanation=payload.explanation,
    )
    db.add(test_case)
    db.commit()
    db.refresh(test_case)
    return test_case


@router.put("/test-cases/{test_case_id}", response_model=TestCaseTeacherResponse)
def update_test_case(
    test_case_id: int,
    payload: TestCaseUpdate,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    test_case = _get_test_case_or_404(db, test_case_id)
    _assert_can_manage_problem(test_case.problem, current_user)

    updates = payload.model_dump(exclude_unset=True)
    for field_name, field_value in updates.items():
        setattr(test_case, field_name, field_value)

    db.commit()
    db.refresh(test_case)
    return test_case


@router.delete("/test-cases/{test_case_id}")
def delete_test_case(
    test_case_id: int,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    test_case = _get_test_case_or_404(db, test_case_id)
    _assert_can_manage_problem(test_case.problem, current_user)

    db.delete(test_case)
    db.commit()
    return {
        "message": "Test case deleted successfully",
        "test_case_id": test_case_id,
    }


@router.patch(
    "/test-cases/{test_case_id}/review",
    response_model=TestCaseTeacherResponse,
)
def review_test_case(
    test_case_id: int,
    payload: TestCaseReviewRequest,
    db: DbSession,
    current_user: TeacherOrAdmin,
):
    test_case = _get_test_case_or_404(db, test_case_id)
    _assert_can_manage_problem(test_case.problem, current_user)

    test_case.approval_status = payload.approval_status
    if payload.explanation is not None:
        test_case.explanation = payload.explanation
    test_case.reviewed_by = current_user.id
    test_case.reviewed_at = datetime.now(UTC)

    db.commit()
    db.refresh(test_case)
    return test_case
