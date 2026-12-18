import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.submission import Submission
    from app.models.test_case import TestCase
    from app.models.user import User


class ProblemDifficulty(str, enum.Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ScoringMode(str, enum.Enum):
    PARTIAL = "partial"
    ALL_OR_NOTHING = "all_or_nothing"


class Problem(Base):
    """Coding assessment problem created by teachers or admins."""

    __tablename__ = "problems"
    __table_args__ = (
        CheckConstraint("time_limit_ms > 0", name="ck_problems_time_limit_positive"),
        CheckConstraint("memory_limit_kb > 0", name="ck_problems_memory_limit_positive"),
        CheckConstraint("output_limit_kb > 0", name="ck_problems_output_limit_positive"),
        CheckConstraint("max_score > 0", name="ck_problems_max_score_positive"),
        CheckConstraint("execution_weight >= 0", name="ck_problems_exec_weight_non_neg"),
        CheckConstraint("ai_weight >= 0", name="ck_problems_ai_weight_non_neg"),
        CheckConstraint(
            "(execution_weight + ai_weight) > 0",
            name="ck_problems_total_weight_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(220),
        unique=True,
        index=True,
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[ProblemDifficulty] = mapped_column(
        Enum(
            ProblemDifficulty,
            name="problem_difficulty",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=ProblemDifficulty.MEDIUM,
        nullable=False,
        index=True,
    )
    constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_format: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_format: Mapped[str | None] = mapped_column(Text, nullable=True)
    examples: Mapped[list[dict[str, str]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    time_limit_ms: Mapped[int] = mapped_column(
        Integer,
        default=2000,
        nullable=False,
    )
    memory_limit_kb: Mapped[int] = mapped_column(
        Integer,
        default=262144,
        nullable=False,
    )
    output_limit_kb: Mapped[int] = mapped_column(
        Integer,
        default=1024,
        nullable=False,
    )
    max_score: Mapped[int] = mapped_column(
        Integer,
        default=100,
        nullable=False,
    )
    scoring_mode: Mapped[ScoringMode] = mapped_column(
        Enum(
            ScoringMode,
            name="problem_scoring_mode",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=ScoringMode.PARTIAL,
        nullable=False,
    )
    execution_weight: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )
    ai_weight: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    auto_release_results: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    supported_languages: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=lambda: ["python", "cpp", "java", "javascript"],
        nullable=False,
    )
    starter_code: Mapped[dict[str, str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    # Never serialized in student-facing endpoints.
    reference_solutions: Mapped[dict[str, str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
    )
    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
        index=True,
    )
    created_by: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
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

    author: Mapped["User"] = relationship(
        back_populates="created_problems",
        foreign_keys=[created_by],
    )
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="TestCase.order_index",
    )
    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="problem",
    )

    def __repr__(self) -> str:
        return f"<Problem id={self.id} slug={self.slug!r} published={self.is_published}>"
