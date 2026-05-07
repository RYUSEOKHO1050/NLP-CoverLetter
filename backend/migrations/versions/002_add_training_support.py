"""add training support

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('applications', 
        sa.Column('is_training', sa.Boolean(), nullable=False, server_default='false'))
    op.create_index('idx_applications_is_training', 'applications', ['is_training'])
    
    op.alter_column('answers', 'claim_id',
                    existing_type=sa.String(),
                    nullable=True)
    
    op.add_column('answers', 
        sa.Column('source_question', 
                  sa.Enum('Q1', 'Q2', 'Q3', name='sourcequestion'), 
                  nullable=True))
    
    op.drop_constraint('uq_answers_app_claim_stage', 'answers', type_='unique')
    
    op.create_check_constraint(
        'check_answer_has_claim_or_source',
        'answers',
        '(claim_id IS NOT NULL) OR (source_question IS NOT NULL)'
    )
    
    op.create_index(
        'uq_answers_app_claim_stage',
        'answers',
        ['application_id', 'claim_id', 'stage'],
        unique=True,
        postgresql_where=sa.text('claim_id IS NOT NULL')
    )
    
    op.create_index(
        'uq_answers_app_source_stage',
        'answers',
        ['application_id', 'source_question', 'stage'],
        unique=True,
        postgresql_where=sa.text('claim_id IS NULL')
    )


def downgrade() -> None:
    op.drop_index('uq_answers_app_source_stage', table_name='answers')
    op.drop_index('uq_answers_app_claim_stage', table_name='answers')
    op.drop_constraint('check_answer_has_claim_or_source', 'answers', type_='check')
    op.create_unique_constraint('uq_answers_app_claim_stage', 'answers', 
                                ['application_id', 'claim_id', 'stage'])
    op.drop_column('answers', 'source_question')
    op.alter_column('answers', 'claim_id',
                    existing_type=sa.String(),
                    nullable=False)
    op.drop_index('idx_applications_is_training', table_name='applications')
    op.drop_column('applications', 'is_training')

