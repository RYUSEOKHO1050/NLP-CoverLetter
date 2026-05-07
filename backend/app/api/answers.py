"""
답변 관련 API 엔드포인트 모듈

답변 제출 API를 제공합니다.
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.api.dependencies import get_application_or_404, get_claim_or_404, raise_http_exception
from app.schemas.answer import AnswerCreate, AnswerSubmitResponse
from app.schemas.common import SuccessResponse
from app.models.answer import Answer
from app.utils.uuid import generate_uuid
from app.services.vector_db import get_vector_db

router = APIRouter(tags=["answers"])


@router.post(
    "/answers",
    response_model=SuccessResponse[AnswerSubmitResponse],
    status_code=status.HTTP_201_CREATED,
    summary="답변 제출",
    description="""
    Claim의 특정 단계(Q1/Q2/Q3)에 대한 답변을 제출합니다.
    답변은 PostgreSQL과 Vector DB에 저장됩니다.
    
    ### 처리 과정
    1. Application 및 Claim 존재 확인
    2. 중복 답변 확인 (application_id, claim_id, stage로 unique)
    3. Answer를 PostgreSQL에 저장
    4. Answer embedding을 Vector DB에 저장
    
    ### 주의사항
    - 각 Claim의 Q1, Q2, Q3 단계별로 답변을 제출해야 합니다.
    - 동일한 단계의 답변은 중복 제출할 수 없습니다.
    """,
    response_description="저장 완료 응답 (saved: true)",
    responses={
        201: {"description": "답변이 성공적으로 제출되었습니다."},
        400: {"description": "Application/Claim 미존재 또는 중복 답변 제출"},
        404: {"description": "Application 또는 Claim을 찾을 수 없습니다."},
        500: {"description": "서버 내부 오류"}
    }
)
async def submit_answer(
    request: AnswerCreate,
    db: Session = Depends(get_db)
):
    """
    답변 제출
    
    Claim의 특정 단계(Q1/Q2/Q3)에 대한 답변을 제출합니다.
    답변은 PostgreSQL과 Vector DB에 저장됩니다.
    
    Args:
        request: 답변 정보 (application_id, claim_id, stage, answer_text, time_spent_sec)
        db: 데이터베이스 세션
    
    Returns:
        저장 완료 응답 (saved: true)
    
    Raises:
        HTTPException: Application/Claim 미존재 또는 중복 답변 제출 시 에러
    """
    # Application 및 Claim 존재 확인
    get_application_or_404(request.application_id, db)
    get_claim_or_404(request.claim_id, db)

    # 중복 답변 확인 (application_id, claim_id, stage로 unique)
    existing_answer = db.query(Answer).filter(
        Answer.application_id == request.application_id,
        Answer.claim_id == request.claim_id,
        Answer.stage == request.stage
    ).first()

    if existing_answer:
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "ANSWER_ALREADY_EXISTS", "해당 단계의 답변은 이미 제출되었습니다.")

    # Answer 저장
    answer_id = generate_uuid()
    answer = Answer(
        id=answer_id,
        application_id=request.application_id,
        claim_id=request.claim_id,
        stage=request.stage,
        answer_text=request.answer_text,
        time_spent_sec=request.time_spent_sec
    )
    db.add(answer)
    db.commit()

    # Vector DB에 Answer embedding 저장
    vector_db = get_vector_db()
    vector_db.add_answer_embedding(
        answer_id=answer_id,
        answer_text=request.answer_text,
        question_id=None,
        claim_id=request.claim_id,
        stage=request.stage.value
    )

    return SuccessResponse(
        data=AnswerSubmitResponse(saved=True)
    )

