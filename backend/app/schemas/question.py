from pydantic import BaseModel, Field
from app.models.question import QuestionStage
from typing import List
from datetime import datetime


class QuestionCreate(BaseModel):
    """질문 생성 (내부용)"""
    stage: QuestionStage
    question: str


class QuestionResponse(BaseModel):
    """질문 응답"""
    stage: QuestionStage = Field(
        ...,
        description="질문 단계 (Q1, Q2, Q3)",
        example="Q1"
    )
    question: str = Field(
        ...,
        description="질문 텍스트",
        example="이 주장에서 문제 상황을 구체적으로 설명해주세요."
    )

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "stage": "Q1",
                "question": "이 주장에서 문제 상황을 구체적으로 설명해주세요."
            }
        }


class ClaimWithQuestions(BaseModel):
    """Claim과 질문 묶음"""
    claim_id: str = Field(
        ...,
        description="Claim ID",
        example="550e8400-e29b-41d4-a716-446655440000"
    )
    raw_text: str = Field(
        ...,
        description="Claim 원문 텍스트",
        example="저는 대학에서 컴퓨터공학을 전공하며 다양한 프로젝트를 수행했습니다."
    )
    questions: List[QuestionResponse] = Field(
        ...,
        description="해당 Claim에 대한 질문 리스트 (Q1, Q2, Q3)"
    )


class QuestionGenerateResponse(BaseModel):
    """질문 생성 응답"""
    application_id: str = Field(
        ...,
        description="Application ID",
        example="550e8400-e29b-41d4-a716-446655440000"
    )
    question_set_count: int = Field(
        ...,
        description="생성된 질문 세트 개수",
        example=5,
        ge=0
    )
    status: str = Field(
        ...,
        description="Application 상태",
        example="WAITING_FOR_ANSWER"
    )


class QuestionSetResponse(BaseModel):
    """질문 세트 응답"""
    claims: List[ClaimWithQuestions] = Field(
        ...,
        description="Claim별 질문 리스트"
    )

