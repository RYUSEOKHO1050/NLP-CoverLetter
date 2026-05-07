"""
VerificationResult 모델 모듈

검증 결과를 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, ForeignKey, DateTime, func, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class ReasonCode(str, enum.Enum):
    """검증 실패 이유 코드 Enum"""
    # Q1 관련
    Q1_STRUCTURE_INSUFFICIENT = "Q1_STRUCTURE_INSUFFICIENT"
    Q1_QUESTION_MISMATCH = "Q1_QUESTION_MISMATCH"
    
    # Q2 관련
    Q2_ROLE_UNCLEAR = "Q2_ROLE_UNCLEAR"
    Q2_SCOPE_MISSING = "Q2_SCOPE_MISSING"
    
    # Q3 관련
    Q3_NO_VERIFIABLE_TARGET = "Q3_NO_VERIFIABLE_TARGET"
    
    # PASS
    PASS = "PASS"


class VerificationResult(Base):
    """
    검증 결과 테이블 모델
    
    Claim별 Q1/Q2/Q3 단계별 검증 결과를 저장합니다.
    """
    __tablename__ = "verification_results"

    id = Column(String, primary_key=True, index=True)
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_id = Column(String, ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(String(8), nullable=False)
    verdict = Column(String(8), nullable=False)
    reason_code = Column(SQLEnum(ReasonCode), nullable=False)
    verdict_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('application_id', 'claim_id', 'stage', name='uq_verification_results_app_claim_stage'),
    )

    application = relationship("Application", back_populates="verification_results")
    claim = relationship("Claim")

