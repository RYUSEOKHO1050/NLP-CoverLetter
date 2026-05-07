"""
질문 관련 API 엔드포인트 모듈

Claim별 질문 생성 및 조회 API를 제공합니다.
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.api.dependencies import get_application_or_404, raise_http_exception
from app.schemas.question import QuestionGenerateResponse, QuestionSetResponse as QuestionSetResp, ClaimWithQuestions, QuestionResponse
from app.schemas.common import SuccessResponse
from app.models.application import Application, ApplicationStatus
from app.models.claim import Claim
from app.models.question_set import QuestionSet
from app.models.question import Question
from app.services.question_generator import QuestionGeneratorService

router = APIRouter(prefix="/applications", tags=["questions"])


@router.post(
    "/{application_id}/questions",
    response_model=SuccessResponse[QuestionGenerateResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Claim별 질문 생성",
    description="""
    Claim을 confidence 기준으로 정렬 후 상위 n개를 선택하여
    각 Claim에 대해 Q1/Q2/Q3 검증 질문을 생성·저장합니다.
    
    ### 처리 과정
    1. Application 존재 확인
    2. Claim 존재 확인
    3. 각 Claim에 대해 Q1/Q2/Q3 질문 생성
    4. Application 상태를 WAITING_FOR_ANSWER로 업데이트
    """,
    response_description="생성된 질문 세트 정보 (question_set_count, status)",
    responses={
        201: {"description": "질문이 성공적으로 생성되었습니다."},
        400: {"description": "Claim 파싱이 완료되지 않았거나 질문 생성 실패"},
        404: {"description": "Application을 찾을 수 없습니다."},
        500: {"description": "서버 내부 오류"}
    }
)
async def generate_questions(
    application_id: str,
    db: Session = Depends(get_db)
):
    """
    Claim별 질문 생성
    
    Claim을 confidence 기준으로 정렬 후 상위 n개를 선택하여
    각 Claim에 대해 Q1/Q2/Q3 검증 질문을 생성·저장합니다.
    
    Args:
        application_id: 질문을 생성할 Application ID
        db: 데이터베이스 세션
    
    Returns:
        생성된 질문 세트 정보 (question_set_count, status)
    
    Raises:
        HTTPException: Claim 미준비 또는 질문 생성 실패 시 에러
    """
    application = get_application_or_404(application_id, db)

    # Claim 존재 확인
    claims = db.query(Claim).filter(Claim.application_id == application_id).all()
    if not claims:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "CLAIM_NOT_READY", "Claim 파싱이 완료되지 않았습니다.")

    try:
        # 질문 생성 서비스 호출
        question_generator = QuestionGeneratorService(db)
        question_set_count = await question_generator.generate_questions_for_claims(application_id, claims)

        # 상태를 WAITING_FOR_ANSWER로 업데이트
        application.status = ApplicationStatus.WAITING_FOR_ANSWER
        db.commit()

        return SuccessResponse(
            data=QuestionGenerateResponse(
                application_id=application_id,
                question_set_count=question_set_count,
                status="WAITING_FOR_ANSWER"
            )
        )
    except Exception as e:
        raise_http_exception(status.HTTP_500_INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", f"질문 생성 중 오류가 발생했습니다: {str(e)}")


@router.get(
    "/{application_id}/questions",
    response_model=SuccessResponse[QuestionSetResp],
    summary="질문 조회",
    description="""
    Application에 속한 Claim별 Q1/Q2/Q3 질문을 조회합니다.
    이미 생성된 질문만 반환합니다.
    
    ### 응답 구조
    - 각 Claim별로 질문 세트가 반환됩니다.
    - 각 질문 세트는 Q1, Q2, Q3 단계별 질문을 포함합니다.
    """,
    response_description="Claim별 질문 리스트",
    responses={
        200: {"description": "질문이 성공적으로 조회되었습니다."},
        404: {"description": "Application을 찾을 수 없거나 질문이 아직 생성되지 않았습니다."}
    }
)
async def get_questions(
    application_id: str,
    db: Session = Depends(get_db)
):
    """
    질문 조회
    
    Application에 속한 Claim별 Q1/Q2/Q3 질문을 조회합니다.
    이미 생성된 질문만 반환합니다.
    
    Args:
        application_id: 조회할 Application ID
        db: 데이터베이스 세션
    
    Returns:
        Claim별 질문 리스트
    
    Raises:
        HTTPException: 질문이 생성되지 않았을 경우 404 에러
    """
    get_application_or_404(application_id, db)

    # Claim을 통해 QuestionSet 조회
    claims = db.query(Claim).filter(Claim.application_id == application_id).all()
    claim_ids = [claim.id for claim in claims]
    question_sets = db.query(QuestionSet).filter(
        QuestionSet.claim_id.in_(claim_ids)
    ).all()

    if not question_sets:
        raise_http_exception(status.HTTP_404_NOT_FOUND, "QUESTIONS_NOT_FOUND", "질문이 아직 생성되지 않았습니다.")

    claims_with_questions = []
    for qs in question_sets:
        claim = db.query(Claim).filter(Claim.id == qs.claim_id).first()
        if not claim:
            continue

        questions = db.query(Question).filter(
            Question.question_set_id == qs.id
        ).order_by(Question.stage).all()

        claims_with_questions.append(
            ClaimWithQuestions(
                claim_id=claim.id,
                raw_text=claim.raw_text,
                questions=[
                    QuestionResponse(stage=q.stage, question=q.question_text)
                    for q in questions
                ]
            )
        )

    return SuccessResponse(
        data=QuestionSetResp(claims=claims_with_questions)
    )

