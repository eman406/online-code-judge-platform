import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.problem import Problem
    from app.models.submission_result import SubmissionTestResult
    from app.models.user import User


class TestCaseSource(str, enum.Enum):
    __test__ = False

    MANUAL = "manual"
    AI_GENERATED = "ai_generated"


class TestCaseApprovalStatus(str, enum.Enum):
    __test__ = False

    APPROVED = "approved"
    PENDING = "pending"
    REJECTED = "rejected"


class TestCase(Base):
    """Public or hidden test case associated with a coding problem."""

    __test__ = False
    __tablename__ = "test_cases"
    __table_args__ = (
        CheckConstraint("points >= 0", name="ck_test_cases_points_non_negative"),
        CheckConstraint("order_index >= 0", name="ck_test_cases_order_non_negative"),
        Index(
            "ix_test_cases_problem_visibility_status",
            "problem_id",
            "is_hidden",
            "approval_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    problem_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("problems.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    input_data: Mapped[str] = mapped_column(Text, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    is_hidden: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )
    points: Mapped[int] = mapped_column(
        Integer,
        default=10,
        nullable=False,
    )
    order_index: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    source: Mapped[TestCaseSource] = mapped_column(
        Enum(
            TestCaseSource,
            name="test_case_source",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=TestCaseSource.MANUAL,
        nullable=False,
    )
    approval_status: Mapped[TestCaseApprovalStatus] = mapped_column(
        Enum(
            TestCaseApprovalStatus,
            name="test_case_approval_status",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=TestCaseApprovalStatus.PENDING,
        nullable=False,
        index=True,
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    problem: Mapped["Problem"] = relationship(back_populates="test_cases")
    reviewer: Mapped["User | None"] = relationship(
        back_populates="reviewed_test_cases",
        foreign_keys=[reviewed_by],
    )
    submission_results: Mapped[list["SubmissionTestResult"]] = relationship(
        back_populates="test_case",
        cascade="all, delete-orphan",
    )

    @property
    def is_visible_to_students(self) -> bool:
        """Return True only for approved public sample test cases."""
        return (
            not self.is_hidden
            and self.approval_status == TestCaseApprovalStatus.APPROVED
        )

    def to_student_safe_dict(self) -> dict[str, object]:
        """Serialize test case safely without exposing hidden inputs or outputs."""
        data: dict[str, object] = {
            "id": self.id,
            "problem_id": self.problem_id,
            "is_hidden": self.is_hidden,
            "points": self.points,
            "order_index": self.order_index,
        }
        if self.is_visible_to_students:
            data["input_data"] = self.input_data
            data["expected_output"] = self.expected_output
            data["explanation"] = self.explanation
        return data

    def __repr__(self) -> str:
        # Never expose input_data or expected_output in object representations.
        return (
            f"<TestCase id={self.id} problem_id={self.problem_id} "
            f"is_hidden={self.is_hidden} status={self.approval_status.value}>"
        )
