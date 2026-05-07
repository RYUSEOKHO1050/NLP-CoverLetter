"""
Claim 모델 모듈

지원서에서 추출된 검증 대상 주장을 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, Float, Integer, ForeignKey, Enum as SQLEnum, Text, DateTime, func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class ClaimType(str, enum.Enum):
    """Claim 타입 Enum"""
    MOTIVATION = "MOTIVATION"
    CAPABILITY = "CAPABILITY"
    PERSISTENCE = "PERSISTENCE"
    PROJECT_EXPERIENCE = "PROJECT_EXPERIENCE"


class ClaimSubType(str, enum.Enum):
    """Claim 하위 타입 Enum"""
    PROBLEM = "PROBLEM"
    ACTION = "ACTION"
    RESULT = "RESULT"
    ROLE = "ROLE"
    MIXED = "MIXED"


class SourceQuestion(str, enum.Enum):
    """출처 질문 Enum"""
    Q1 = "Q1"
    Q2 = "Q2"
    Q3 = "Q3"


class Claim(Base):
    """
    Claim 테이블 모델
    
    지원서에서 추출된 검증 대상 주장을 저장합니다.
    """
    __tablename__ = "claims"

    id = Column(String, primary_key=True, index=True)
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    source_question = Column(SQLEnum(SourceQuestion), nullable=True)
    claim_type = Column(SQLEnum(ClaimType), nullable=False)
    sub_type = Column(SQLEnum(ClaimSubType), nullable=False)
    raw_text = Column(Text, nullable=False)
    start_char = Column(Integer, nullable=False)
    end_char = Column(Integer, nullable=False)
    confidence = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    application = relationship("Application", back_populates="claims")
    question_sets = relationship("QuestionSet", back_populates="claim", cascade="all, delete-orphan")
    answers = relationship("Answer", cascade="all, delete-orphan")
    verification_results = relationship("VerificationResult", cascade="all, delete-orphan")

