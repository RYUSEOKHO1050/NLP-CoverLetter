"""
Claim 관련 API 엔드포인트 모듈

파싱된 Claim 조회 API를 제공합니다.
"""
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.db.base import get_db
from app.api.dependencies import get_application_or_404, raise_http_exception
from app.schemas.claim import (
    ClaimResponse, 
    ClaimListResponse, 
    ClaimSpan,
    ClaimDetailedResponse,
    ClaimDetailedListResponse
)
from app.schemas.common import SuccessResponse
from app.schemas.application import ApplicationTextInput
from app.models.claim import Claim
from app.services.pipeline import ClaimPipeline

router = APIRouter(prefix="/applications", tags=["claims"])


@router.get(
    "/{application_id}/claims",
    response_model=SuccessResponse[ClaimListResponse],
    summary="파싱된 Claim 조회",
    description="""
    Application에 속한 파싱된 Claim 리스트를 조회합니다.
    confidence 기준으로 내림차순 정렬하여 반환합니다.
    
    ### 응답 구조
    - 각 Claim은 claim_id, application_id, raw_text, claim_type, sub_type, span, source_question, confidence를 포함합니다.
    - span은 start_char와 end_char를 포함하여 원문에서의 위치를 나타냅니다.
    """,
    response_description="파싱된 Claim 리스트",
    responses={
        200: {"description": "Claim이 성공적으로 조회되었습니다."},
        404: {"description": "Application을 찾을 수 없거나 Claim이 아직 파싱되지 않았습니다."}
    }
)
async def get_claims(
    application_id: str,
    db: Session = Depends(get_db)
):
    """
    파싱된 Claim 조회
    
    Application에 속한 파싱된 Claim 리스트를 조회합니다.
    confidence 기준으로 내림차순 정렬하여 반환합니다.
    
    Args:
        application_id: 조회할 Application ID
        db: 데이터베이스 세션
    
    Returns:
        파싱된 Claim 리스트
    
    Raises:
        HTTPException: Application이 존재하지 않거나 Claim이 파싱되지 않았을 경우 404 에러
    """
    get_application_or_404(application_id, db)

    # Claim 조회 (confidence 기준 내림차순 정렬)
    claims = db.query(Claim).filter(
        Claim.application_id == application_id
    ).order_by(Claim.confidence.desc()).all()

    if not claims:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "CLAIMS_NOT_FOUND", "Claim이 아직 파싱되지 않았습니다.")

    # ClaimResponse 리스트 생성
    claim_responses = []
    for claim in claims:
        claim_responses.append(
            ClaimResponse(
                claim_id=claim.id,
                application_id=claim.application_id,
                raw_text=claim.raw_text,
                claim_type=claim.claim_type,
                sub_type=claim.sub_type,
                span=ClaimSpan(
                    start_char=claim.start_char,
                    end_char=claim.end_char
                ),
                source_question=claim.source_question,
                confidence=claim.confidence
            )
        )

    return SuccessResponse(
        data=ClaimListResponse(claims=claim_responses)
    )


@router.post(
    "/test/classify",
    response_model=SuccessResponse[ClaimDetailedListResponse],
    status_code=status.HTTP_200_OK,
    summary="Claim 분류 테스트 (A/B 안)",
    description="""
    텍스트를 입력받아 Claim 분류 결과를 상세히 반환하는 테스트용 API입니다.
    
    ### 주요 기능
    - rule_score, model_score, claim_type_scores, sub_type_scores 등 상세 분류 결과 반환
    - confidence 비율 조정 가능 (rule_weight, model_weight 파라미터)
    - A안(baseline) / B안(finetuned) 모델 선택 가능
    
    ### 파라미터
    - rule_weight: rule_score 가중치 (기본값: 0.7)
    - model_weight: model_score 가중치 (기본값: 0.3)
    - provider: 사용할 모델 ("baseline" 또는 "finetuned", 기본값: "baseline")
    - rule_weight + model_weight = 1.0 이어야 함
    
    ### 응답 구조
    - 각 Claim의 상세 분류 정보 포함
    - rule_score, model_score, confidence
    - claim_type_scores, sub_type_scores 분포
    - source_question_prob 분포
    - 사용된 rule_weight, model_weight 정보
    """,
    response_description="Claim 상세 분류 결과 리스트",
    responses={
        200: {"description": "분류 결과가 성공적으로 반환되었습니다."},
        400: {"description": "파라미터 유효성 검증 실패"}
    }
)
async def test_classify_claims(
    texts: list[ApplicationTextInput],
    rule_weight: Optional[float] = Query(0.7, ge=0.0, le=1.0, description="rule_score 가중치"),
    model_weight: Optional[float] = Query(0.3, ge=0.0, le=1.0, description="model_score 가중치"),
    provider: Optional[str] = Query("baseline", description="사용할 모델 (baseline 또는 finetuned)")
):
    """
    Claim 분류 테스트 (A/B 안)
    
    텍스트를 입력받아 Claim 분류 결과를 상세히 반환합니다.
    confidence 비율을 조정하고 모델을 선택하여 테스트할 수 있습니다.
    
    Args:
        texts: 지원서 텍스트 리스트 (Q1/Q2/Q3)
        rule_weight: rule_score 가중치 (기본값: 0.7)
        model_weight: model_score 가중치 (기본값: 0.3)
        provider: 사용할 모델 ("baseline" 또는 "finetuned", 기본값: "baseline")
    
    Returns:
        Claim 상세 분류 결과 리스트
    
    Raises:
        HTTPException: 파라미터 유효성 검증 실패 시 에러
    """
    # provider 유효성 검증
    if provider not in ["baseline", "finetuned"]:
        raise_http_exception(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_PROVIDER",
            f"provider는 'baseline' 또는 'finetuned'여야 합니다. (현재: {provider})"
        )
    
    # 가중치 합 검증
    if abs(rule_weight + model_weight - 1.0) > 1e-6:
        raise_http_exception(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_WEIGHTS",
            f"가중치 합이 1이어야 합니다. (rule_weight={rule_weight}, model_weight={model_weight})"
        )
    
    # texts를 (source_question, raw_text) 튜플 리스트로 변환
    texts_tuples = [
        (text_input.source_question.value, text_input.raw_text)
        for text_input in texts
    ]
    
    # 파이프라인 실행
    pipeline = ClaimPipeline()
    claim_dicts = pipeline.process_from_texts(
        texts_tuples,
        rule_weight=rule_weight,
        model_weight=model_weight,
        provider=provider
    )
    
    # ClaimDetailedResponse 리스트 생성
    claim_responses = []
    for claim_dict in claim_dicts:
        claim_responses.append(
            ClaimDetailedResponse(
                claim_id=f"test_{claim_dict.get('span_id', 'unknown')}",
                application_id="test",
                raw_text=claim_dict['raw_text'],
                claim_type=claim_dict['claim_type'],
                sub_type=claim_dict['sub_type'],
                span=ClaimSpan(
                    start_char=claim_dict['start_char'],
                    end_char=claim_dict['end_char']
                ),
                source_question=claim_dict['source_question'],
                confidence=claim_dict['confidence'],
                rule_score=claim_dict['rule_score'],
                model_score=claim_dict['model_score'],
                claim_type_scores=claim_dict['claim_type_scores'],
                sub_type_scores=claim_dict['sub_type_scores'],
                source_question_prob=claim_dict['source_question_prob'],
                rule_weight=claim_dict.get('rule_weight', rule_weight),
                model_weight=claim_dict.get('model_weight', model_weight)
            )
        )
    
    return SuccessResponse(
        data=ClaimDetailedListResponse(claims=claim_responses)
    )

