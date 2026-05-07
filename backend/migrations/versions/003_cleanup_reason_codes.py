"""cleanup reason codes

Revision ID: 003
Revises: 002
Create Date: 2024-01-03 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL에서 enum 값을 제거하려면 새 enum을 만들고 컬럼을 변경해야 함
    # 제거되는 값들: Q1_FLOW_BROKEN, Q1_ABSTRACT_STATEMENT_ONLY, Q2_TEAM_ONLY_DESCRIPTION,
    #                Q2_ROLE_NOT_EXPLICIT, Q2_PERSISTENCE_NOT_DETAILED, Q3_SUBJECTIVE_ONLY,
    #                Q3_NO_CONFIRMATION_PATH, Q3_MOTIVATION_NOT_ACTED
    
    # 1. 제거될 값들을 사용하는 레코드가 있으면 대체 값으로 변경
    # Q1_FLOW_BROKEN, Q1_ABSTRACT_STATEMENT_ONLY -> Q1_STRUCTURE_INSUFFICIENT
    op.execute("""
        UPDATE verification_results 
        SET reason_code = 'Q1_STRUCTURE_INSUFFICIENT'::reasoncode
        WHERE reason_code IN ('Q1_FLOW_BROKEN', 'Q1_ABSTRACT_STATEMENT_ONLY')
    """)
    
    # Q2_TEAM_ONLY_DESCRIPTION, Q2_ROLE_NOT_EXPLICIT, Q2_PERSISTENCE_NOT_DETAILED -> Q2_ROLE_UNCLEAR
    op.execute("""
        UPDATE verification_results 
        SET reason_code = 'Q2_ROLE_UNCLEAR'::reasoncode
        WHERE reason_code IN ('Q2_TEAM_ONLY_DESCRIPTION', 'Q2_ROLE_NOT_EXPLICIT', 'Q2_PERSISTENCE_NOT_DETAILED')
    """)
    
    # Q3_SUBJECTIVE_ONLY, Q3_NO_CONFIRMATION_PATH, Q3_MOTIVATION_NOT_ACTED -> Q3_NO_VERIFIABLE_TARGET
    op.execute("""
        UPDATE verification_results 
        SET reason_code = 'Q3_NO_VERIFIABLE_TARGET'::reasoncode
        WHERE reason_code IN ('Q3_SUBJECTIVE_ONLY', 'Q3_NO_CONFIRMATION_PATH', 'Q3_MOTIVATION_NOT_ACTED')
    """)
    
    # 2. 새로운 enum 타입 생성 (사용되는 코드만 포함)
    op.execute("""
        CREATE TYPE reasoncode_new AS ENUM (
            'Q1_STRUCTURE_INSUFFICIENT',
            'Q1_QUESTION_MISMATCH',
            'Q2_ROLE_UNCLEAR',
            'Q2_SCOPE_MISSING',
            'Q3_NO_VERIFIABLE_TARGET',
            'PASS'
        )
    """)
    
    # 3. 컬럼 타입 변경
    op.execute("""
        ALTER TABLE verification_results 
        ALTER COLUMN reason_code TYPE reasoncode_new 
        USING reason_code::text::reasoncode_new
    """)
    
    # 4. 기존 enum 타입 삭제
    op.execute("DROP TYPE reasoncode")
    
    # 5. 새 enum 타입 이름을 기존 이름으로 변경
    op.execute("ALTER TYPE reasoncode_new RENAME TO reasoncode")


def downgrade() -> None:
    # 기존 enum 타입 복원
    op.execute("""
        CREATE TYPE reasoncode_old AS ENUM (
            'Q1_STRUCTURE_INSUFFICIENT',
            'Q1_FLOW_BROKEN',
            'Q1_QUESTION_MISMATCH',
            'Q1_ABSTRACT_STATEMENT_ONLY',
            'Q2_ROLE_UNCLEAR',
            'Q2_SCOPE_MISSING',
            'Q2_TEAM_ONLY_DESCRIPTION',
            'Q2_ROLE_NOT_EXPLICIT',
            'Q2_PERSISTENCE_NOT_DETAILED',
            'Q3_NO_VERIFIABLE_TARGET',
            'Q3_SUBJECTIVE_ONLY',
            'Q3_NO_CONFIRMATION_PATH',
            'Q3_MOTIVATION_NOT_ACTED',
            'PASS'
        )
    """)
    
    op.execute("""
        ALTER TABLE verification_results 
        ALTER COLUMN reason_code TYPE reasoncode_old 
        USING reason_code::text::reasoncode_old
    """)
    
    op.execute("DROP TYPE reasoncode")
    op.execute("ALTER TYPE reasoncode_old RENAME TO reasoncode")

