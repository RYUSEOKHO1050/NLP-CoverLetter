"""
ApplicationText 모델 모듈

지원서 원문 텍스트를 저장하는 모델을 정의합니다.
"""
from sqlalchemy import Column, String, Text, ForeignKey, DateTime, func, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.claim import SourceQuestion


class ApplicationText(Base):
    """
    지원서 원문 텍스트 테이블 모델
    
    지원서의 Q1/Q2/Q3 원문 텍스트를 저장합니다.
    """
    __tablename__ = "application_texts"

    id = Column(String, primary_key=True, index=True)
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    source_question = Column(SQLEnum(SourceQuestion), nullable=False)
    raw_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('application_id', 'source_question', name='uq_application_texts_app_source'),
    )

    application = relationship("Application", back_populates="texts")

