"""
QuestionSet 모델 모듈

Claim별 질문 세트를 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, ForeignKey, DateTime, func, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base


class QuestionSet(Base):
    """
    질문 세트 테이블 모델
    
    Claim별로 Q1/Q2/Q3 질문을 묶어서 저장합니다.
    """
    __tablename__ = "question_sets"

    id = Column(String, primary_key=True, index=True)
    claim_id = Column(String, ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    generator = Column(String(16), nullable=True)
    prompt_version = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('claim_id', 'prompt_version', name='uq_question_sets_claim_prompt'),
    )

    claim = relationship("Claim", back_populates="question_sets")
    questions = relationship("Question", back_populates="question_set", cascade="all, delete-orphan", order_by="Question.stage")

