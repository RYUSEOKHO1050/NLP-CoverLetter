from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from app.models.claim import SourceQuestion


class ApplicationTextInput(BaseModel):
    """지원서 텍스트 입력"""
    source_question: SourceQuestion = Field(
        ...,
        description="지원서 질문 구분 (Q1, Q2, Q3)",
        example="Q1"
    )
    raw_text: str = Field(
        ...,
        description="지원서 원문 텍스트",
        example="저는 대학에서 컴퓨터공학을 전공하며 다양한 프로젝트를 수행했습니다."
    )

    class Config:
        json_schema_extra = {
            "example": {
                "source_question": "Q1",
                "raw_text": "저는 대학에서 컴퓨터공학을 전공하며 다양한 프로젝트를 수행했습니다."
            }
        }


class ApplicationCreate(BaseModel):
    """지원서 제출 요청"""
    texts: List[ApplicationTextInput] = Field(
        ...,
        description="지원서 텍스트 리스트 (Q1, Q2, Q3)",
        min_length=1,
        max_length=3
    )

    class Config:
        json_schema_extra = {
            "example": {
                "texts": [
                    {
                        "source_question": "Q1",
                        "raw_text": "저는 대학에서 컴퓨터공학을 전공하며 다양한 프로젝트를 수행했습니다."
                    },
                    {
                        "source_question": "Q2",
                        "raw_text": "팀 프로젝트에서 백엔드 개발을 담당하여 API를 설계하고 구현했습니다."
                    },
                    {
                        "source_question": "Q3",
                        "raw_text": "프로젝트 결과로 사용자 만족도가 20% 향상되었습니다."
                    }
                ]
            }
        }


class ApplicationCreateResponse(BaseModel):
    """지원서 생성 응답"""
    application_id: str = Field(
        ...,
        description="생성된 Application ID",
        example="550e8400-e29b-41d4-a716-446655440000"
    )
    status: str = Field(
        ...,
        description="Application 상태",
        example="PARSED"
    )
    claim_count: int = Field(
        ...,
        description="추출된 Claim 개수",
        example=5,
        ge=0
    )


class ApplicationResponse(BaseModel):
    """지원서 응답"""
    id: str
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

