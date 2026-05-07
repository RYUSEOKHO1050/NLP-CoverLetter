from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from app.models.question import QuestionStage


class AnswerCreate(BaseModel):
    """답변 제출 요청"""
    application_id: str = Field(
        ...,
        description="Application ID",
        example="550e8400-e29b-41d4-a716-446655440000"
    )
    claim_id: str = Field(
        ...,
        description="Claim ID",
        example="550e8400-e29b-41d4-a716-446655440001"
    )
    stage: QuestionStage = Field(
        ...,
        description="질문 단계 (Q1, Q2, Q3)",
        example="Q1"
    )
    answer_text: str = Field(
        ...,
        description="답변 텍스트",
        example="대학에서 컴퓨터공학을 전공하며 데이터 구조와 알고리즘을 학습했습니다."
    )
    time_spent_sec: Optional[int] = Field(
        None,
        description="답변 작성에 소요된 시간 (초)",
        example=300,
        ge=0
    )

    class Config:
        json_schema_extra = {
            "example": {
                "application_id": "550e8400-e29b-41d4-a716-446655440000",
                "claim_id": "550e8400-e29b-41d4-a716-446655440001",
                "stage": "Q1",
                "answer_text": "대학에서 컴퓨터공학을 전공하며 데이터 구조와 알고리즘을 학습했습니다.",
                "time_spent_sec": 300
            }
        }


class AnswerSubmitResponse(BaseModel):
    """답변 제출 응답"""
    saved: bool = Field(
        ...,
        description="저장 성공 여부",
        example=True
    )


class AnswerResponse(BaseModel):
    """답변 응답"""
    id: str = Field(
        ...,
        description="Answer ID",
        example="550e8400-e29b-41d4-a716-446655440002"
    )
    question_id: str = Field(
        ...,
        description="Question ID",
        example="550e8400-e29b-41d4-a716-446655440003"
    )
    answer_text: str = Field(
        ...,
        description="답변 텍스트",
        example="대학에서 컴퓨터공학을 전공하며 데이터 구조와 알고리즘을 학습했습니다."
    )
    created_at: datetime = Field(
        ...,
        description="답변 생성 시간"
    )

    class Config:
        from_attributes = True

