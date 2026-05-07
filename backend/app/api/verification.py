"""
검증 관련 API 엔드포인트 모듈

Application 검증 실행 및 결과 조회 API를 제공합니다.
"""
import logging
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.db.base import get_db
from app.api.dependencies import get_application_or_404, raise_http_exception
from app.schemas.verification import VerificationVerifyResponse, VerificationResultResponse, ClaimVerificationResult, VerificationParams
from app.schemas.feedback import DetailedFeedbackRequest, DetailedFeedbackRequestResponse
from app.schemas.common import SuccessResponse
from app.models.claim import Claim
from app.models.question_set import QuestionSet
from app.models.answer import Answer
from app.models.question import Question, QuestionStage
from app.models.verification_result import VerificationResult, ReasonCode
from app.models.application_text import ApplicationText
from app.services.verification import VerificationService
from app.services.feedback_generator import FeedbackGeneratorService

logger = logging.getLogger(__name__)


def _get_failure_message(reason_code: ReasonCode, stage: str) -> str:
    """
    ReasonCode를 채용 담당자가 이해하기 쉬운 메시지로 변환합니다.
    
    Args:
        reason_code: 검증 실패 이유 코드
        stage: 실패한 단계 (Q1, Q2, Q3)
    
    Returns:
        사용자 친화적인 실패 메시지
    """
    messages = {
        # Q1 관련
        ReasonCode.Q1_STRUCTURE_INSUFFICIENT: "시간적 흐름 설명이 부족합니다. 과정을 순서대로 설명하거나 인과관계를 명확히 하지 못했습니다.",
        ReasonCode.Q1_QUESTION_MISMATCH: "질문에 대한 답변이 적절하지 않습니다. 질문의 의도와 답변이 일치하지 않습니다.",
        
        # Q2 관련
        ReasonCode.Q2_ROLE_UNCLEAR: "역할 구분이 불명확합니다. 본인의 기여와 팀원/도구의 기여를 명확히 구분하지 못했습니다.",
        ReasonCode.Q2_SCOPE_MISSING: "기여 범위가 불명확합니다. 본인이 담당한 구체적인 업무 범위를 설명하지 못했습니다.",
        
        # Q3 관련
        ReasonCode.Q3_NO_VERIFIABLE_TARGET: "검증 가능한 증거가 없습니다. 주장을 뒷받침할 수 있는 구체적인 증거나 측정 방식을 제시하지 못했습니다.",
    }
    
    return messages.get(reason_code, f"{stage} 단계에서 검증에 실패했습니다.")

router = APIRouter(prefix="/applications", tags=["verification"])


@router.post(
    "/{application_id}/verify",
    response_model=SuccessResponse[VerificationVerifyResponse],
    status_code=status.HTTP_200_OK,
    summary="Application 검증 실행",
    description="""
    Claim별로 Q1 → Q2 → Q3 순서의 검증을 수행합니다.
    모든 단계의 검증 결과를 저장하여 각 단계별 실패 이유를 확인할 수 있습니다.
    
    ### 검증 과정
    1. Claim과 QuestionSet 존재 확인
    2. 질문이 생성된 Claim만 필터링
    3. 질문이 생성된 Claim의 Q1/Q2/Q3 답변 완료 여부 확인
    4. 각 Claim에 대해 Q1 → Q2 → Q3 순서로 검증 수행 (모든 단계 검증)
    5. 모든 단계의 검증 결과를 VerificationResult에 저장
    
    ### A/B 테스트 지원
    - params 파라미터를 통해 검증 수치를 조정할 수 있습니다.
    - 예: q1_claim_sim_too_low를 0.3으로 낮춰서 더 느슨하게 검증
    - 파라미터가 제공되지 않으면 기본값(설정 파일)을 사용합니다.
    
    ### 사전 조건
    - Claim 파싱 완료 (PARSED 상태)
    - 질문 생성 완료 (WAITING_FOR_ANSWER 상태)
    - 질문이 생성된 Claim의 Q1/Q2/Q3 답변 제출 완료
    """,
    response_description="검증 완료 응답 (status: VERIFIED)",
    responses={
        200: {"description": "검증이 성공적으로 완료되었습니다."},
        400: {"description": "Claim/질문 미준비 또는 답변 미완료"},
        404: {"description": "Application을 찾을 수 없습니다."},
        500: {"description": "서버 내부 오류"}
    }
)
async def verify_application(
    application_id: str,
    params: Optional[VerificationParams] = None,
    db: Session = Depends(get_db)
):
    """
    Application 검증 실행
    
    Claim별로 Q1 → Q2 → Q3 순서의 검증을 수행합니다.
    모든 단계의 검증 결과를 저장하여 각 단계별 실패 이유를 확인할 수 있습니다.
    
    Args:
        application_id: 검증할 Application ID
        params: 검증 파라미터 (A/B 테스트용, 선택사항)
        db: 데이터베이스 세션
    
    Returns:
        검증 완료 응답 (status: VERIFIED)
    
    Raises:
        HTTPException: Claim/질문 미준비 또는 답변 미완료 시 에러
    """
    get_application_or_404(application_id, db)

    # QuestionSet이 있는 Claim만 조회 (질문이 생성된 Claim만)
    # 먼저 Application의 모든 Claim ID 조회
    all_claim_ids = [claim.id for claim in db.query(Claim).filter(Claim.application_id == application_id).all()]
    
    if not all_claim_ids:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "CLAIM_NOT_READY", "Claim이 파싱되지 않았습니다.")
    
    # 질문이 생성된 Claim만 필터링 (QuestionSet이 있는 Claim)
    question_sets = db.query(QuestionSet).filter(
        QuestionSet.claim_id.in_(all_claim_ids)
    ).all()

    if not question_sets:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "CLAIM_NOT_READY", "질문이 생성된 Claim이 없습니다.")

    # 질문이 생성된 Claim ID 목록 추출
    claim_ids_with_questions = [qs.claim_id for qs in question_sets]
    claims = db.query(Claim).filter(Claim.id.in_(claim_ids_with_questions)).all()

    if not claims:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "CLAIM_NOT_READY", "질문이 생성된 Claim을 찾을 수 없습니다.")

    # 질문이 생성된 Claim의 답변이 모두 제출되었는지 확인
    # 질문이 생성된 단계에 대해서만 답변을 요구
    for claim in claims:
        # 해당 Claim의 QuestionSet 찾기
        claim_question_set = next((qs for qs in question_sets if qs.claim_id == claim.id), None)
        if not claim_question_set:
            continue
        
        # 생성된 질문들 조회
        generated_questions = db.query(Question).filter(
            Question.question_set_id == claim_question_set.id
        ).all()
        generated_stages = {q.stage.value for q in generated_questions}
        
        # 질문이 생성된 단계에 대해서만 답변 확인
        for stage in generated_stages:
            answer = db.query(Answer).filter(
                Answer.application_id == application_id,
                Answer.claim_id == claim.id,
                Answer.stage == stage
            ).first()
            if not answer:
                raise_http_exception(status.HTTP_400_BAD_REQUEST, "ANSWERS_INCOMPLETE", f"Claim {claim.id[:8]}...의 {stage} 답변이 제출되지 않았습니다.")

    try:
        # 검증 서비스 호출 (질문이 생성된 Claim과 QuestionSet만 전달)
        verification_service = VerificationService(db, params=params)
        await verification_service.verify_application(application_id, claims, question_sets, params=params)

        return SuccessResponse(
            data=VerificationVerifyResponse(
                application_id=application_id,
                status="VERIFIED"
            )
        )
    except Exception as e:
        raise_http_exception(status.HTTP_500_INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", f"검증 중 오류가 발생했습니다: {str(e)}")


@router.get(
    "/{application_id}/result",
    response_model=SuccessResponse[VerificationResultResponse],
    summary="검증 결과 조회",
    description="""
    Claim별 검증 결과(PASS/FAIL)와 각 단계별 상세 결과를 반환합니다.
    
    ### 응답 구조
    - 각 Claim별로 검증 결과가 반환됩니다.
    - claim_text: Claim 원문 (어떤 주장에 문제가 있는지 확인)
    - verdict: 전체 검증 결과 (PASS, FAIL). 모든 단계가 PASS인 경우만 PASS
    - stages: 각 단계별 검증 결과 배열 (Q1, Q2, Q3)
      - 각 stage에는 stage, verdict, reason_code, failure_message가 포함됩니다
    """,
    response_description="Claim별 검증 결과 리스트",
    responses={
        200: {"description": "검증 결과가 성공적으로 조회되었습니다."},
        404: {"description": "Application을 찾을 수 없거나 검증이 아직 완료되지 않았습니다."}
    }
)
async def get_verification_result(
    application_id: str,
    db: Session = Depends(get_db)
):
    """
    검증 결과 조회
    
    Claim별 검증 결과(PASS/FAIL)와 각 단계별 상세 결과를 반환합니다.
    
    Args:
        application_id: 조회할 Application ID
        db: 데이터베이스 세션
    
    Returns:
        Claim별 검증 결과 리스트 (각 Claim의 stages 배열에 Q1, Q2, Q3 결과 포함)
    
    Raises:
        HTTPException: 검증이 완료되지 않았을 경우 404 에러
    """
    get_application_or_404(application_id, db)

    # 검증 결과 조회
    results = db.query(VerificationResult).filter(
        VerificationResult.application_id == application_id
    ).all()

    if not results:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "RESULT_NOT_READY", "검증이 아직 완료되지 않았습니다.")

    # Claim ID 목록 추출 및 일괄 조회
    claim_ids = list(set(result.claim_id for result in results))
    claims_dict = {
        claim.id: claim.raw_text
        for claim in db.query(Claim).filter(Claim.id.in_(claim_ids)).all()
    }
    
    # Stage별로 여러 row가 있으므로, 각 claim별로 결과 추출
    claim_results_dict = {}
    claim_stages_dict = {}  # 각 claim별 단계별 결과 저장
    
    for result in results:
        claim_id = result.claim_id
        
        # Claim별 기본 정보 초기화
        if claim_id not in claim_results_dict:
            claim_results_dict[claim_id] = {
                "claim_id": claim_id,
                "claim_text": claims_dict.get(claim_id, ""),
                "verdict": "PASS",
                "stages": []
            }
            claim_stages_dict[claim_id] = {}
        
        # 각 단계별 결과 저장
        stage_result = {
            "stage": result.stage,
            "verdict": result.verdict,
            "reason_code": result.reason_code,
            "failure_message": _get_failure_message(result.reason_code, result.stage) if result.verdict == "FAIL" else None
        }
        claim_stages_dict[claim_id][result.stage] = stage_result
        
        # FAIL이 있으면 전체 verdict를 FAIL로 업데이트
        if result.verdict == "FAIL":
            claim_results_dict[claim_id]["verdict"] = "FAIL"
    
    # 각 claim별로 stages 리스트 생성 (Q1, Q2, Q3 순서)
    # 질문이 생성되지 않은 단계도 확인하여 표시
    from app.models.question_set import QuestionSet
    from app.models.question import Question
    
    for claim_id in claim_results_dict:
        stages_list = []
        
        # 해당 Claim의 QuestionSet 찾기
        claim_question_set = db.query(QuestionSet).filter(
            QuestionSet.claim_id == claim_id
        ).first()
        
        # 생성된 질문 단계 확인
        generated_stages = set()
        if claim_question_set:
            questions = db.query(Question).filter(
                Question.question_set_id == claim_question_set.id
            ).all()
            generated_stages = {q.stage.value for q in questions}
        
        for stage in ["Q1", "Q2", "Q3"]:
            if stage in claim_stages_dict[claim_id]:
                # 검증 결과가 있는 경우
                stages_list.append(claim_stages_dict[claim_id][stage])
            elif stage not in generated_stages:
                # 질문이 생성되지 않은 경우
                from app.schemas.verification import StageVerificationResult
                stages_list.append(StageVerificationResult(
                    stage=stage,
                    verdict="SKIPPED",
                    reason_code=ReasonCode.PASS,  # SKIPPED를 위한 별도 코드가 없으므로 PASS 사용
                    failure_message="질문이 생성되지 않았습니다."
                ))
        claim_results_dict[claim_id]["stages"] = stages_list
    
    claim_results = [
        ClaimVerificationResult(**data)
        for data in claim_results_dict.values()
    ]

    return SuccessResponse(
        data=VerificationResultResponse(claims=claim_results)
    )


@router.post(
    "/{application_id}/feedback/detailed",
    response_model=SuccessResponse[DetailedFeedbackRequestResponse],
    status_code=status.HTTP_200_OK,
    summary="상세 피드백 생성",
    description="""
    검증 실패 케이스에 대한 LLM 기반 상세 피드백을 생성합니다.
    
    ### 처리 과정
    1. Application 및 Claim 존재 확인
    2. 검증 결과 확인 (FAIL인 경우만 피드백 생성 가능)
    3. 답변 및 질문 정보 조회
    4. LLM을 사용하여 상세 피드백 생성 (OpenAI 또는 Gemini)
    
    ### A/B 테스트
    - provider 쿼리 파라미터를 지정하지 않으면 랜덤으로 OpenAI 또는 Gemini 선택
    - provider를 지정하면 해당 프로바이더 사용 ("openai" 또는 "gemini")
    - A/B 테스트 결과 분석을 위해 사용된 프로바이더 정보가 응답에 포함됨
    
    ### 비용
    - LLM API 호출 비용이 발생합니다
    - OpenAI: 약 $0.001~0.01 per request (모델에 따라 상이)
    - Gemini: 약 $0.0001~0.001 per request (모델에 따라 상이)
    """,
    response_description="생성된 상세 피드백",
    responses={
        200: {"description": "상세 피드백이 성공적으로 생성되었습니다."},
        400: {"description": "검증 결과가 PASS이거나 정보가 부족한 경우"},
        404: {"description": "Application, Claim 또는 검증 결과를 찾을 수 없습니다."}
    }
)
async def generate_detailed_feedback(
    application_id: str,
    request: DetailedFeedbackRequest,
    provider: Optional[str] = Query(None, description="LLM 프로바이더 (openai, gemini). None이면 랜덤 선택"),
    db: Session = Depends(get_db)
):
    """
    상세 피드백 생성
    
    검증 실패 케이스에 대한 LLM 기반 상세 피드백을 생성합니다.
    OpenAI와 Gemini를 모두 지원하며, A/B 테스트를 위한 랜덤 선택 기능을 제공합니다.
    
    Args:
        application_id: Application ID
        request: 피드백 요청 정보 (claim_id, stage, reason_code)
        provider: LLM 프로바이더 ("openai", "gemini", None). None이면 랜덤 선택
        db: 데이터베이스 세션
    
    Returns:
        생성된 상세 피드백 정보
    
    Raises:
        HTTPException: 검증 결과가 PASS이거나 정보가 부족한 경우 에러
    """
    # Application 존재 확인
    get_application_or_404(application_id, db)
    
    # Claim 존재 확인
    claim = db.query(Claim).filter(Claim.id == request.claim_id).first()
    if not claim:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "CLAIM_NOT_FOUND", "Claim을 찾을 수 없습니다.")
    
    # 검증 결과 확인 (FAIL인 경우만 피드백 생성 가능)
    verification_result = db.query(VerificationResult).filter(
        VerificationResult.application_id == application_id,
        VerificationResult.claim_id == request.claim_id,
        VerificationResult.stage == request.stage
    ).first()
    
    if not verification_result:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "VERIFICATION_RESULT_NOT_FOUND", "검증 결과를 찾을 수 없습니다.")
    
    if verification_result.verdict == "PASS":
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "VERIFICATION_PASSED", "검증이 통과한 경우 상세 피드백을 생성할 수 없습니다.")
    
    # ReasonCode 확인
    try:
        reason_code = ReasonCode(request.reason_code)
    except ValueError:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "INVALID_REASON_CODE", f"유효하지 않은 reason_code입니다: {request.reason_code}")
    
    # Stage를 QuestionStage enum으로 변환
    try:
        question_stage = QuestionStage(request.stage)
    except ValueError:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "INVALID_STAGE", f"유효하지 않은 stage입니다: {request.stage}")
    
    # 답변 조회
    answer = db.query(Answer).filter(
        Answer.application_id == application_id,
        Answer.claim_id == request.claim_id,
        Answer.stage == question_stage
    ).first()
    
    if not answer:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "ANSWER_NOT_FOUND", "답변을 찾을 수 없습니다.")
    
    # 질문 조회 (있는 경우)
    question_text = None
    question_set = db.query(QuestionSet).filter(QuestionSet.claim_id == request.claim_id).first()
    if question_set:
        question = db.query(Question).filter(
            Question.question_set_id == question_set.id,
            Question.stage == question_stage
        ).first()
        if question:
            question_text = question.question_text
    
    # 자소서 원문 조회 (있는 경우)
    original_text = None
    app_text = db.query(ApplicationText).filter(
        ApplicationText.application_id == application_id,
        ApplicationText.source_question == claim.source_question
    ).first()
    if app_text:
        original_text = app_text.raw_text
    
    try:
        # 피드백 생성 서비스 호출
        feedback_service = FeedbackGeneratorService(db, provider=provider)
        feedback_result = await feedback_service.generate_feedback(
            claim_text=claim.raw_text,
            stage=request.stage,
            reason_code=reason_code,
            answer_text=answer.answer_text,
            question_text=question_text,
            original_text=original_text
        )
        
        return SuccessResponse(
            data=DetailedFeedbackRequestResponse(
                application_id=application_id,
                claim_id=request.claim_id,
                stage=request.stage,
                feedback=feedback_result
            )
        )
    except Exception as e:
        logger.error(f"피드백 생성 실패 (application_id: {application_id}, claim_id: {request.claim_id}): {str(e)}")
        raise_http_exception(status.HTTP_500_INTERNAL_SERVER_ERROR, "FEEDBACK_GENERATION_FAILED", f"피드백 생성 중 오류가 발생했습니다: {str(e)}")

