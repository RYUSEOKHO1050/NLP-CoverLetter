"""initial schema

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # applications 테이블
    op.create_table(
        'applications',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('status', sa.Enum('PARSING', 'PARSED', 'WAITING_FOR_ANSWER', 'VERIFIED', name='applicationstatus'), nullable=False, server_default='PARSING'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_applications_id'), 'applications', ['id'], unique=False)

    # application_texts 테이블
    op.create_table(
        'application_texts',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('application_id', sa.String(), nullable=False),
        sa.Column('source_question', sa.Enum('Q1', 'Q2', 'Q3', name='sourcequestion'), nullable=False),
        sa.Column('raw_text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('application_id', 'source_question', name='uq_application_texts_app_source')
    )
    op.create_index(op.f('ix_application_texts_id'), 'application_texts', ['id'], unique=False)
    op.create_index(op.f('ix_application_texts_application_id'), 'application_texts', ['application_id'], unique=False)

    # claims 테이블
    op.create_table(
        'claims',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('application_id', sa.String(), nullable=False),
        sa.Column('source_question', sa.Enum('Q1', 'Q2', 'Q3', name='sourcequestion'), nullable=True),
        sa.Column('claim_type', sa.Enum('MOTIVATION', 'CAPABILITY', 'PERSISTENCE', 'PROJECT_EXPERIENCE', name='claimtype'), nullable=False),
        sa.Column('sub_type', sa.Enum('PROBLEM', 'ACTION', 'RESULT', 'ROLE', 'MIXED', name='claimsubtype'), nullable=False),
        sa.Column('raw_text', sa.Text(), nullable=False),
        sa.Column('start_char', sa.Integer(), nullable=False),
        sa.Column('end_char', sa.Integer(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_claims_id'), 'claims', ['id'], unique=False)
    op.create_index(op.f('ix_claims_application_id'), 'claims', ['application_id'], unique=False)

    # question_sets 테이블
    op.create_table(
        'question_sets',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('claim_id', sa.String(), nullable=False),
        sa.Column('generator', sa.String(16), nullable=True),
        sa.Column('prompt_version', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['claim_id'], ['claims.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('claim_id', 'prompt_version', name='uq_question_sets_claim_prompt')
    )
    op.create_index(op.f('ix_question_sets_id'), 'question_sets', ['id'], unique=False)
    op.create_index(op.f('ix_question_sets_claim_id'), 'question_sets', ['claim_id'], unique=False)

    # questions 테이블
    op.create_table(
        'questions',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('question_set_id', sa.String(), nullable=False),
        sa.Column('stage', sa.Enum('Q1', 'Q2', 'Q3', name='questionstage'), nullable=False),
        sa.Column('question_text', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['question_set_id'], ['question_sets.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('question_set_id', 'stage', name='uq_questions_set_stage')
    )
    op.create_index(op.f('ix_questions_id'), 'questions', ['id'], unique=False)
    op.create_index(op.f('ix_questions_question_set_id'), 'questions', ['question_set_id'], unique=False)

    # answers 테이블
    op.create_table(
        'answers',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('application_id', sa.String(), nullable=False),
        sa.Column('claim_id', sa.String(), nullable=False),
        sa.Column('stage', sa.Enum('Q1', 'Q2', 'Q3', name='questionstage'), nullable=False),
        sa.Column('answer_text', sa.Text(), nullable=False),
        sa.Column('time_spent_sec', sa.Integer(), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['claim_id'], ['claims.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_answers_id'), 'answers', ['id'], unique=False)
    op.create_index(op.f('ix_answers_application_id'), 'answers', ['application_id'], unique=False)
    op.create_index(op.f('ix_answers_claim_id'), 'answers', ['claim_id'], unique=False)
    # ERD 구조: application_id, claim_id, stage로 unique 제약
    op.create_unique_constraint('uq_answers_app_claim_stage', 'answers', ['application_id', 'claim_id', 'stage'])

    # verification_results 테이블
    op.create_table(
        'verification_results',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('application_id', sa.String(), nullable=False),
        sa.Column('claim_id', sa.String(), nullable=False),
        sa.Column('stage', sa.String(8), nullable=False),
        sa.Column('verdict', sa.String(8), nullable=False),
        sa.Column('reason_code', sa.Enum('Q1_STRUCTURE_INSUFFICIENT', 'Q1_FLOW_BROKEN', 'Q1_QUESTION_MISMATCH', 'Q1_ABSTRACT_STATEMENT_ONLY', 'Q2_ROLE_UNCLEAR', 'Q2_SCOPE_MISSING', 'Q2_TEAM_ONLY_DESCRIPTION', 'Q2_ROLE_NOT_EXPLICIT', 'Q2_PERSISTENCE_NOT_DETAILED', 'Q3_NO_VERIFIABLE_TARGET', 'Q3_SUBJECTIVE_ONLY', 'Q3_NO_CONFIRMATION_PATH', 'Q3_MOTIVATION_NOT_ACTED', 'PASS', name='reasoncode'), nullable=False),
        sa.Column('verdict_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['claim_id'], ['claims.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('application_id', 'claim_id', 'stage', name='uq_verification_results_app_claim_stage')
    )
    op.create_index(op.f('ix_verification_results_id'), 'verification_results', ['id'], unique=False)
    op.create_index(op.f('ix_verification_results_application_id'), 'verification_results', ['application_id'], unique=False)
    op.create_index(op.f('ix_verification_results_claim_id'), 'verification_results', ['claim_id'], unique=False)


def downgrade() -> None:
    op.drop_constraint('uq_verification_results_app_claim_stage', 'verification_results', type_='unique')
    op.drop_index(op.f('ix_verification_results_claim_id'), table_name='verification_results')
    op.drop_index(op.f('ix_verification_results_application_id'), table_name='verification_results')
    op.drop_index(op.f('ix_verification_results_id'), table_name='verification_results')
    op.drop_table('verification_results')
    
    op.drop_constraint('uq_answers_app_claim_stage', 'answers', type_='unique')
    op.drop_index(op.f('ix_answers_claim_id'), table_name='answers')
    op.drop_index(op.f('ix_answers_application_id'), table_name='answers')
    op.drop_index(op.f('ix_answers_id'), table_name='answers')
    op.drop_table('answers')
    
    op.drop_constraint('uq_questions_set_stage', 'questions', type_='unique')
    op.drop_index(op.f('ix_questions_question_set_id'), table_name='questions')
    op.drop_index(op.f('ix_questions_id'), table_name='questions')
    op.drop_table('questions')
    
    op.drop_constraint('uq_question_sets_claim_prompt', 'question_sets', type_='unique')
    op.drop_index(op.f('ix_question_sets_claim_id'), table_name='question_sets')
    op.drop_index(op.f('ix_question_sets_id'), table_name='question_sets')
    op.drop_table('question_sets')
    
    op.drop_index(op.f('ix_claims_application_id'), table_name='claims')
    op.drop_index(op.f('ix_claims_id'), table_name='claims')
    op.drop_table('claims')
    
    op.drop_constraint('uq_application_texts_app_source', 'application_texts', type_='unique')
    op.drop_index(op.f('ix_application_texts_application_id'), table_name='application_texts')
    op.drop_index(op.f('ix_application_texts_id'), table_name='application_texts')
    op.drop_table('application_texts')
    
    op.drop_index(op.f('ix_applications_id'), table_name='applications')
    op.drop_table('applications')
    
    # Enum 타입 제거
    op.execute('DROP TYPE IF EXISTS applicationstatus')
    op.execute('DROP TYPE IF EXISTS reasoncode')
    op.execute('DROP TYPE IF EXISTS questionstage')
    op.execute('DROP TYPE IF EXISTS sourcequestion')
    op.execute('DROP TYPE IF EXISTS claimsubtype')
    op.execute('DROP TYPE IF EXISTS claimtype')
