"""extend judge problem submission ai fields

Revision ID: 8b8170245cd6
Revises: 595ac4346a56
Create Date: 2026-12-16 20:30:10.255686

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '8b8170245cd6'
down_revision: Union[str, Sequence[str], None] = '595ac4346a56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('ai_evaluations', sa.Column('provider_name', sa.String(length=50), server_default=sa.text("'fallback'"), nullable=False))
    op.add_column('ai_evaluations', sa.Column('suspicious_patterns', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), server_default=sa.text("'[]'"), nullable=False))
    op.add_column('ai_evaluations', sa.Column('is_hardcoded_suspected', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('problems', sa.Column('examples', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), server_default=sa.text("'[]'"), nullable=False))
    op.add_column('problems', sa.Column('output_limit_kb', sa.Integer(), server_default=sa.text('1024'), nullable=False))
    op.add_column('problems', sa.Column('scoring_mode', sa.Enum('partial', 'all_or_nothing', name='problem_scoring_mode', native_enum=False), server_default=sa.text("'partial'"), nullable=False))
    op.add_column('problems', sa.Column('execution_weight', sa.Float(), server_default=sa.text('1.0'), nullable=False))
    op.add_column('problems', sa.Column('ai_weight', sa.Float(), server_default=sa.text('0.0'), nullable=False))
    op.add_column('problems', sa.Column('auto_release_results', sa.Boolean(), server_default=sa.text('true'), nullable=False))
    op.add_column('problems', sa.Column('reference_solutions', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), server_default=sa.text("'{}'"), nullable=False))
    op.create_check_constraint('ck_problems_output_limit_positive', 'problems', 'output_limit_kb > 0')
    op.create_check_constraint('ck_problems_exec_weight_non_neg', 'problems', 'execution_weight >= 0')
    op.create_check_constraint('ck_problems_ai_weight_non_neg', 'problems', 'ai_weight >= 0')
    op.create_check_constraint('ck_problems_total_weight_positive', 'problems', '(execution_weight + ai_weight) > 0')

    op.add_column('submissions', sa.Column('execution_score', sa.Float(), server_default=sa.text('0.0'), nullable=False))
    op.add_column('submissions', sa.Column('ai_score', sa.Float(), nullable=True))
    op.add_column('submissions', sa.Column('override_score', sa.Float(), nullable=True))
    op.add_column('submissions', sa.Column('override_reason', sa.Text(), nullable=True))
    op.add_column('submissions', sa.Column('overridden_by', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('overridden_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('submissions', sa.Column('is_released', sa.Boolean(), server_default=sa.text('true'), nullable=False))
    op.add_column('submissions', sa.Column('released_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('submissions', sa.Column('released_by', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('error_message', sa.Text(), nullable=True))
    op.create_index(op.f('ix_submissions_is_released'), 'submissions', ['is_released'], unique=False)
    op.create_index(op.f('ix_submissions_overridden_by'), 'submissions', ['overridden_by'], unique=False)
    op.create_foreign_key('fk_submissions_overridden_by_users', 'submissions', 'users', ['overridden_by'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_submissions_released_by_users', 'submissions', 'users', ['released_by'], ['id'], ondelete='SET NULL')

    # Update CHECK constraints on verdict columns to include 'OLE'
    op.execute("ALTER TABLE submissions DROP CONSTRAINT IF EXISTS submission_verdict")
    op.create_check_constraint(
        'submission_verdict',
        'submissions',
        "verdict IN ('pending', 'AC', 'WA', 'TLE', 'MLE', 'OLE', 'RE', 'CE', 'IE')",
    )
    op.execute("ALTER TABLE submission_test_results DROP CONSTRAINT IF EXISTS submission_test_verdict")
    op.create_check_constraint(
        'submission_test_verdict',
        'submission_test_results',
        "verdict IN ('pending', 'AC', 'WA', 'TLE', 'MLE', 'OLE', 'RE', 'CE', 'IE')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE submission_test_results DROP CONSTRAINT IF EXISTS submission_test_verdict")
    op.create_check_constraint(
        'submission_test_verdict',
        'submission_test_results',
        "verdict IN ('pending', 'AC', 'WA', 'TLE', 'MLE', 'RE', 'CE', 'IE')",
    )
    op.execute("ALTER TABLE submissions DROP CONSTRAINT IF EXISTS submission_verdict")
    op.create_check_constraint(
        'submission_verdict',
        'submissions',
        "verdict IN ('pending', 'AC', 'WA', 'TLE', 'MLE', 'RE', 'CE', 'IE')",
    )
    op.drop_constraint('fk_submissions_released_by_users', 'submissions', type_='foreignkey')
    op.drop_constraint('fk_submissions_overridden_by_users', 'submissions', type_='foreignkey')
    op.drop_index(op.f('ix_submissions_overridden_by'), table_name='submissions')
    op.drop_index(op.f('ix_submissions_is_released'), table_name='submissions')
    op.drop_column('submissions', 'error_message')
    op.drop_column('submissions', 'released_by')
    op.drop_column('submissions', 'released_at')
    op.drop_column('submissions', 'is_released')
    op.drop_column('submissions', 'overridden_at')
    op.drop_column('submissions', 'overridden_by')
    op.drop_column('submissions', 'override_reason')
    op.drop_column('submissions', 'override_score')
    op.drop_column('submissions', 'ai_score')
    op.drop_column('submissions', 'execution_score')
    op.drop_constraint('ck_problems_total_weight_positive', 'problems', type_='check')
    op.drop_constraint('ck_problems_ai_weight_non_neg', 'problems', type_='check')
    op.drop_constraint('ck_problems_exec_weight_non_neg', 'problems', type_='check')
    op.drop_constraint('ck_problems_output_limit_positive', 'problems', type_='check')
    op.drop_column('problems', 'reference_solutions')
    op.drop_column('problems', 'auto_release_results')
    op.drop_column('problems', 'ai_weight')
    op.drop_column('problems', 'execution_weight')
    op.drop_column('problems', 'scoring_mode')
    op.drop_column('problems', 'output_limit_kb')
    op.drop_column('problems', 'examples')
    op.drop_column('ai_evaluations', 'is_hardcoded_suspected')
    op.drop_column('ai_evaluations', 'suspicious_patterns')
    op.drop_column('ai_evaluations', 'provider_name')
