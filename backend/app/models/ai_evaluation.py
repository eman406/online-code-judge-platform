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


class AIEvaluationStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class AIEvaluation(Base):
    """AI-assisted qualitative and rubric evaluation of a submission."""

    __tablename__ = "ai_evaluations"
    __table_args__ = (
        CheckConstraint(
            "overall_score IS NULL OR (overall_score >= 0 AND overall_score <= 100)",
            name="ck_ai_evaluations_score_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    submission_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("submissions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_name: Mapped[str] = mapped_column(
        String(50),
        default="fallback",
        nullable=False,
    )
    prompt_version: Mapped[str] = mapped_column(
        String(50),
        default="v1",
        nullable=False,
    )
    status: Mapped[AIEvaluationStatus] = mapped_column(
        Enum(
            AIEvaluationStatus,
            name="ai_evaluation_status",
            native_enum=False,
            values_callable=lambda enum_class: [m.value for m in enum_class],
        ),
        default=AIEvaluationStatus.PENDING,
        nullable=False,
        index=True,
    )
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    rubric_scores: Mapped[dict[str, float]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    feedback_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    improvements: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    suspicious_patterns: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    is_hardcoded_suspected: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    submission: Mapped["Submission"] = relationship(back_populates="ai_evaluation")

    def __repr__(self) -> str:
        return (
            f"<AIEvaluation id={self.id} submission_id={self.submission_id} "
            f"status={self.status.value}>"
        )
