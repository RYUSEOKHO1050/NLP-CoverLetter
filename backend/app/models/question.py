"""
Question 모델 모듈

검증 질문을 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, Text, ForeignKey, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class QuestionStage(str, enum.Enum):
    """질문 단계 Enum"""
    Q1 = "Q1"
    Q2 = "Q2"
    Q3 = "Q3"


class Question(Base):
    """
    질문 테이블 모델
    
    Q1/Q2/Q3 검증 질문을 저장합니다.
    """
    __tablename__ = "questions"

    id = Column(String, primary_key=True, index=True)
    question_set_id = Column(String, ForeignKey("question_sets.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(SQLEnum(QuestionStage), nullable=False)
    question_text = Column(Text, nullable=False)

    __table_args__ = (
        UniqueConstraint('question_set_id', 'stage', name='uq_questions_set_stage'),
    )

    question_set = relationship("QuestionSet", back_populates="questions")

