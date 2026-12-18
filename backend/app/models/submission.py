import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.ai_evaluation import AIEvaluation
    from app.models.problem import Problem
    from app.models.submission_result import SubmissionTestResult
    from app.models.user import User


class ProgrammingLanguage(str, enum.Enum):
    PYTHON = "python"
    CPP = "cpp"
    JAVA = "java"
    JAVASCRIPT = "javascript"


class SubmissionStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SubmissionVerdict(str, enum.Enum):
    PENDING = "pending"
    AC = "AC"
    WA = "WA"
    TLE = "TLE"
    MLE = "MLE"
    OLE = "OLE"
    RE = "RE"
    CE = "CE"
    IE = "IE"


class Submission(Base):
    """Code submission made by a user for a problem."""

    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint("score >= 0", name="ck_submissions_score_non_negative"),
        CheckConstraint("max_score > 0", name="ck_submissions_max_score_positive"),
        Index(
            "ix_submissions_user_problem_created",
            "user_id",
            "problem_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    problem_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("problems.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    language: Mapped[ProgrammingLanguage] = mapped_column(
        Enum(
            ProgrammingLanguage,
            name="programming_language",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        nullable=False,
        index=True,
    )
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(
            SubmissionStatus,
            name="submission_status",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=SubmissionStatus.QUEUED,
        nullable=False,
        index=True,
    )
    verdict: Mapped[SubmissionVerdict] = mapped_column(
        Enum(
            SubmissionVerdict,
            name="submission_verdict",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=SubmissionVerdict.PENDING,
        nullable=False,
        index=True,
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    execution_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ai_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    override_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    overridden_by: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    overridden_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_released: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    released_by: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    max_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    passed_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    total_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    execution_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    memory_used_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compile_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user: Mapped["User"] = relationship(
        back_populates="submissions",
        foreign_keys=[user_id],
    )
    overrider: Mapped["User | None"] = relationship(
        foreign_keys=[overridden_by],
    )
    releaser: Mapped["User | None"] = relationship(
        foreign_keys=[released_by],
    )
    problem: Mapped["Problem"] = relationship(back_populates="submissions")
    test_results: Mapped[list["SubmissionTestResult"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    ai_evaluation: Mapped["AIEvaluation | None"] = relationship(
        back_populates="submission",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<Submission id={self.id} user_id={self.user_id} "
            f"problem_id={self.problem_id} verdict={self.verdict.value}>"
        )
