"""
피드백 관련 스키마 모듈

LLM 기반 상세 피드백 생성을 위한 스키마를 정의합니다.
"""
from pydantic import BaseModel, Field
from typing import Optional


class DetailedFeedbackRequest(BaseModel):
    """상세 피드백 요청"""
    claim_id: str = Field(..., description="Claim ID")
    stage: str = Field(..., description="검증 단계 (Q1, Q2, Q3)", example="Q2")
    reason_code: str = Field(..., description="검증 실패 이유 코드", example="Q2_ROLE_UNCLEAR")


class DetailedFeedbackResponse(BaseModel):
    """상세 피드백 응답"""
    feedback: str = Field(..., description="LLM이 생성한 상세 피드백")
    provider: str = Field(..., description="사용된 LLM 프로바이더 (openai 또는 gemini)")
    model: str = Field(..., description="사용된 LLM 모델")
    token_count: Optional[int] = Field(None, description="사용된 토큰 수 (가능한 경우)")


class DetailedFeedbackRequestResponse(BaseModel):
    """상세 피드백 요청 응답"""
    application_id: str = Field(..., description="Application ID")
    claim_id: str = Field(..., description="Claim ID")
    stage: str = Field(..., description="검증 단계")
    feedback: DetailedFeedbackResponse = Field(..., description="생성된 상세 피드백")

