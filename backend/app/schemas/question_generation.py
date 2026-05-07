"""
질문 생성 스키마 모듈

LLM 질문 생성 결과를 위한 Pydantic 스키마를 정의합니다.
"""
from typing import List, Literal
from pydantic import BaseModel, Field


class FollowUpQuestion(BaseModel):
    """후속 질문 스키마"""
    stage: Literal["Q1", "Q2", "Q3"] = Field(description="검증 단계 (Q1:구조, Q2:경계, Q3:검증가능성)")
    validation: bool = Field(description="질문 생성 가능 여부 (True: 생성됨, False: 생성 불가/지침에 따라 생략)")
    question: str = Field(description="지원자에게 던질 구체적인 검증 질문 (생성 불가 시 빈 문자열)")
    theory: str = Field(description="적용된 심리학 이론 (예: CBCA - 예상 밖의 중단)")
    focus: str = Field(description="질문이 검증하려는 핵심 포인트")
    rationale: str = Field(description="질문을 생성하게 된 근거 (키워드 등)")


class QuestionOutput(BaseModel):
    """질문 생성 결과 스키마"""
    claim_id: str
    followup_questions: List[FollowUpQuestion]

