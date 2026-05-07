from pydantic import BaseModel, Field
from app.models.verification_result import ReasonCode
from typing import Optional, List


class VerificationParams(BaseModel):
    """검증 파라미터"""
    # Q1 검증 수치
    q1_min_length: Optional[int] = Field(None, description="Q1 최소 답변 길이", example=20)
    q1_original_sim_too_high: Optional[float] = Field(None, description="Q1 원문 유사도 상한 (너무 유사)", example=0.9)
    q1_claim_sim_too_high: Optional[float] = Field(None, description="Q1 Claim 유사도 상한 (너무 유사)", example=0.85)
    q1_original_sim_too_low: Optional[float] = Field(None, description="Q1 원문 유사도 하한 (너무 다름)", example=0.3)
    q1_claim_sim_too_low: Optional[float] = Field(None, description="Q1 Claim 유사도 하한 (너무 다름)", example=0.4)
    q1_question_sim_min: Optional[float] = Field(None, description="Q1 질문-답변 관련성 최소값", example=0.4)
    q1_length_ratio_min: Optional[float] = Field(None, description="Q1 답변/Claim 길이 비율 최소값", example=1.2)
    
    # Q2 검증 수치
    q2_min_length: Optional[int] = Field(None, description="Q2 최소 답변 길이", example=20)
    q2_q1_sim_min: Optional[float] = Field(None, description="Q2-Q1 유사도 하한", example=0.4)
    q2_q1_sim_max: Optional[float] = Field(None, description="Q2-Q1 유사도 상한", example=0.9)
    q2_claim_sim_min: Optional[float] = Field(None, description="Q2 Claim 유사도 하한", example=0.4)
    q2_length_ratio_min: Optional[float] = Field(None, description="Q2/Q1 길이 비율 최소값", example=0.8)
    
    # Q3 검증 수치
    q3_min_length: Optional[int] = Field(None, description="Q3 최소 답변 길이", example=20)
    q3_q2_sim_min: Optional[float] = Field(None, description="Q3-Q2 유사도 하한", example=0.4)
    q3_claim_sim_min: Optional[float] = Field(None, description="Q3 Claim 유사도 하한", example=0.4)


class VerificationVerifyResponse(BaseModel):
    """검증 실행 응답"""
    application_id: str = Field(
        ...,
        description="Application ID",
        example="550e8400-e29b-41d4-a716-446655440000"
    )
    status: str = Field(
        ...,
        description="Application 상태",
        example="VERIFIED"
    )


class StageVerificationResult(BaseModel):
    """단계별 검증 결과"""
    stage: str = Field(
        ...,
        description="검증 단계 (Q1, Q2, Q3)",
        example="Q1"
    )
    verdict: str = Field(
        ...,
        description="검증 결과 (PASS, FAIL, SKIPPED). SKIPPED는 질문이 생성되지 않은 경우",
        example="PASS"
    )
    reason_code: ReasonCode = Field(
        ...,
        description="검증 실패 이유 코드",
        example=ReasonCode.PASS
    )
    failure_message: Optional[str] = Field(
        None,
        description="채용 담당자가 이해하기 쉬운 실패 이유 설명. PASS인 경우 None",
        example="시간적 흐름 설명이 부족합니다. 과정을 순서대로 설명하거나 인과관계를 명확히 하지 못했습니다."
    )


class ClaimVerificationResult(BaseModel):
    """Claim별 검증 결과"""
    claim_id: str = Field(
        ...,
        description="Claim ID",
        example="550e8400-e29b-41d4-a716-446655440001"
    )
    claim_text: str = Field(
        ...,
        description="Claim 원문 (채용 담당자가 어떤 주장에 문제가 있는지 확인)",
        example="프로젝트에서 React를 사용하여 대시보드를 개발했습니다."
    )
    verdict: str = Field(
        ...,
        description="전체 검증 결과 (PASS, FAIL). 모든 단계가 PASS인 경우만 PASS",
        example="PASS"
    )
    stages: List[StageVerificationResult] = Field(
        ...,
        description="각 단계별 검증 결과 (Q1, Q2, Q3). 각 단계의 verdict, reason_code, failure_message 포함",
        example=[
            {"stage": "Q1", "verdict": "PASS", "reason_code": "PASS", "failure_message": None},
            {"stage": "Q2", "verdict": "FAIL", "reason_code": "Q2_ROLE_UNCLEAR", "failure_message": "역할 구분이 불명확합니다."},
            {"stage": "Q3", "verdict": "PASS", "reason_code": "PASS", "failure_message": None}
        ]
    )

    class Config:
        json_schema_extra = {
            "example": {
                "claim_id": "550e8400-e29b-41d4-a716-446655440001",
                "claim_text": "프로젝트에서 React를 사용하여 대시보드를 개발했습니다.",
                "verdict": "PASS",
                "stages": [
                    {"stage": "Q1", "verdict": "PASS", "reason_code": "PASS", "failure_message": None},
                    {"stage": "Q2", "verdict": "PASS", "reason_code": "PASS", "failure_message": None},
                    {"stage": "Q3", "verdict": "PASS", "reason_code": "PASS", "failure_message": None}
                ]
            }
        }


class VerificationResultResponse(BaseModel):
    """검증 결과 조회 응답"""
    claims: List[ClaimVerificationResult] = Field(
        ...,
        description="Claim별 검증 결과 리스트"
    )

