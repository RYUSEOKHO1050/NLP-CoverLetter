"""
Application 모델 모듈

지원서 메인 테이블 모델을 정의합니다.
"""
from sqlalchemy import Column, String, DateTime, func, Enum as SQLEnum, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class ApplicationStatus(str, enum.Enum):
    """Application 상태 Enum"""
    PARSING = "PARSING"
    PARSED = "PARSED"
    WAITING_FOR_ANSWER = "WAITING_FOR_ANSWER"
    VERIFIED = "VERIFIED"


class Application(Base):
    """
    지원서 메인 테이블 모델
    
    지원서의 기본 정보와 상태를 저장합니다.
    """
    __tablename__ = "applications"

    id = Column(String, primary_key=True, index=True)
    status = Column(SQLEnum(ApplicationStatus), nullable=False, default=ApplicationStatus.PARSING)
    is_training = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    texts = relationship("ApplicationText", back_populates="application", cascade="all, delete-orphan")
    claims = relationship("Claim", back_populates="application", cascade="all, delete-orphan")
    answers = relationship("Answer", cascade="all, delete-orphan")
    verification_results = relationship("VerificationResult", back_populates="application", cascade="all, delete-orphan")

