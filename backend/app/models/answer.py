"""
Answer 모델 모듈

답변을 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, Text, ForeignKey, DateTime, func, Integer, Enum as SQLEnum, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.question import QuestionStage
from app.models.claim import SourceQuestion


class Answer(Base):
    """답변 테이블 모델"""
    __tablename__ = "answers"

    id = Column(String, primary_key=True, index=True)
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_id = Column(String, ForeignKey("claims.id", ondelete="CASCADE"), nullable=True, index=True)
    source_question = Column(SQLEnum(SourceQuestion), nullable=True)
    stage = Column(SQLEnum(QuestionStage), nullable=False)
    answer_text = Column(Text, nullable=False)
    time_spent_sec = Column(Integer, nullable=True)
    submitted_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            '(claim_id IS NOT NULL) OR (source_question IS NOT NULL)',
            name='check_answer_has_claim_or_source'
        ),
    )

    application = relationship("Application")
    claim = relationship("Claim")

