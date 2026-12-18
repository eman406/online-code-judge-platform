from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.submission import SubmissionVerdict

if TYPE_CHECKING:
    from app.models.submission import Submission
    from app.models.test_case import TestCase


class SubmissionTestResult(Base):
    """Per-test-case execution outcome for a submission."""

    __tablename__ = "submission_test_results"
    __table_args__ = (
        UniqueConstraint(
            "submission_id",
            "test_case_id",
            name="uq_submission_test_case",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    submission_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("submissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_case_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("test_cases.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    snapshot_is_hidden: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    snapshot_points: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    snapshot_order_index: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verdict: Mapped[SubmissionVerdict] = mapped_column(
        Enum(
            SubmissionVerdict,
            name="submission_test_verdict",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        nullable=False,
    )
    execution_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    memory_used_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    submission: Mapped["Submission"] = relationship(back_populates="test_results")
    test_case: Mapped["TestCase | None"] = relationship(
        back_populates="submission_results"
    )

    def to_student_safe_dict(self) -> dict[str, object]:
        """Return student-safe result without exposing hidden test case outputs."""
        is_hidden = (
            self.test_case.is_hidden if self.test_case else self.snapshot_is_hidden
        )
        data: dict[str, object] = {
            "id": self.id,
            "submission_id": self.submission_id,
            "test_case_id": self.test_case_id,
            "passed": self.passed,
            "verdict": self.verdict.value,
            "execution_time_ms": self.execution_time_ms,
            "memory_used_kb": self.memory_used_kb,
            "is_hidden": is_hidden,
        }
        if (self.test_case and self.test_case.is_visible_to_students) or (
            self.test_case is None and not self.snapshot_is_hidden
        ):
            data["actual_output"] = self.actual_output
            data["error_output"] = self.error_output
        return data

    def __repr__(self) -> str:
        return (
            f"<SubmissionTestResult id={self.id} submission_id={self.submission_id} "
            f"test_case_id={self.test_case_id} passed={self.passed}>"
        )
