from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from app.models.claim import ClaimType, ClaimSubType, SourceQuestion


class ClaimSpan(BaseModel):
    """Claim의 원문 위치"""
    start_char: int
    end_char: int


class ClaimCreate(BaseModel):
    """Claim 생성 (내부용)"""
    raw_text: str
    claim_type: ClaimType
    sub_type: ClaimSubType
    span: ClaimSpan
    source_question: Optional[SourceQuestion] = None
    confidence: float


class ClaimResponse(BaseModel):
    """Claim 응답"""
    claim_id: str
    application_id: str
    raw_text: str
    claim_type: ClaimType
    sub_type: ClaimSubType
    span: ClaimSpan
    source_question: Optional[SourceQuestion] = None
    confidence: float

    class Config:
        from_attributes = True


class ClaimListResponse(BaseModel):
    """Claim 리스트 응답"""
    claims: List[ClaimResponse] = Field(
        ...,
        description="Claim 리스트",
        example=[]
    )


class ClaimDetailedResponse(BaseModel):
    """Claim 상세 분류 결과 응답 (테스트용)"""
    claim_id: str
    application_id: str
    raw_text: str
    claim_type: ClaimType
    sub_type: ClaimSubType
    span: ClaimSpan
    source_question: Optional[SourceQuestion] = None
    confidence: float
    rule_score: float
    model_score: float
    claim_type_scores: Dict[str, float] = Field(
        ...,
        description="ClaimType별 점수 분포"
    )
    sub_type_scores: Dict[str, float] = Field(
        ...,
        description="SubType별 점수 분포"
    )
    source_question_prob: Dict[str, float] = Field(
        ...,
        description="SourceQuestion별 확률 분포"
    )
    rule_weight: float = Field(
        ...,
        description="사용된 rule_score 가중치"
    )
    model_weight: float = Field(
        ...,
        description="사용된 model_score 가중치"
    )


class ClaimDetailedListResponse(BaseModel):
    """Claim 상세 분류 결과 리스트 응답 (테스트용)"""
    claims: List[ClaimDetailedResponse] = Field(
        ...,
        description="Claim 상세 분류 결과 리스트",
        example=[]
    )

