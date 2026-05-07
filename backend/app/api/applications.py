"""
Application 관련 API 엔드포인트 모듈

지원서 제출 및 Claim 파싱 API를 제공합니다.
"""
import logging
from fastapi import APIRouter, Depends, status, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.base import get_db, SessionLocal
from app.api.dependencies import raise_http_exception
from app.schemas.application import ApplicationCreate, ApplicationCreateResponse, ApplicationTextInput
from app.models.claim import SourceQuestion
from app.schemas.common import SuccessResponse
from app.utils.uuid import generate_uuid
from app.models.application import Application, ApplicationStatus
from app.models.application_text import ApplicationText
from app.services.claim_parser import ClaimParserService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post(
    "",
    response_model=SuccessResponse[ApplicationCreateResponse],
    status_code=status.HTTP_201_CREATED,
    summary="지원서 제출 및 Claim 파싱",
    description="""
    지원서 원문(Q1/Q2/Q3)을 입력받아 Application을 생성하고,
    Claim Parser를 통해 Claim 후보를 추출·저장합니다.
    
    ### 처리 과정
    1. Application 생성 (상태: PARSING)
    2. ApplicationText 저장
    3. 즉시 응답 반환 (상태: PARSING)
    4. 백그라운드에서 Claim 파싱 실행
    5. 파싱 완료 후 상태를 PARSED로 업데이트
    """,
    response_description="생성된 Application 정보 (application_id, status, claim_count)",
    responses={
        201: {"description": "지원서가 성공적으로 생성되고 Claim이 파싱되었습니다."},
        400: {"description": "텍스트 유효성 검증 실패"},
        500: {"description": "서버 내부 오류"}
    }
)
async def create_application(
    request: ApplicationCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    지원서 제출 및 Claim 파싱
    
    지원서 원문(Q1/Q2/Q3)을 입력받아 Application을 생성하고,
    Claim Parser를 통해 Claim 후보를 추출·저장합니다.
    
    Args:
        request: 지원서 텍스트 리스트 (Q1/Q2/Q3)
        db: 데이터베이스 세션
    
    Returns:
        생성된 Application 정보 (application_id, status, claim_count)
    
    Raises:
        HTTPException: 텍스트 유효성 검증 실패 또는 서버 오류 시 에러
    """
    try:
        # Application 생성 (초기 상태: PARSING)
        application_id = generate_uuid()
        application = Application(id=application_id, status=ApplicationStatus.PARSING)
        db.add(application)
        db.flush()

        # ApplicationText 저장
        for text_input in request.texts:
            text_id = generate_uuid()
            app_text = ApplicationText(
                id=text_id,
                application_id=application_id,
                source_question=text_input.source_question,
                raw_text=text_input.raw_text
            )
            db.add(app_text)

        db.commit()

        # Claim 파싱을 백그라운드 태스크로 실행
        # Pydantic 모델을 딕셔너리로 변환하여 전달
        texts_dict = [
            {
                "source_question": text_input.source_question.value,
                "raw_text": text_input.raw_text
            }
            for text_input in request.texts
        ]
        background_tasks.add_task(
            parse_claims_background,
            application_id=application_id,
            texts=texts_dict
        )

        # 즉시 응답 반환 (상태: PARSING)
        return SuccessResponse(
            data=ApplicationCreateResponse(
                application_id=application_id,
                status="PARSING",
                claim_count=0
            )
        )

    except ValueError as e:
        db.rollback()
        raise_http_exception(status.HTTP_400_BAD_REQUEST, "INVALID_TEXT", str(e))
    except Exception as e:
        db.rollback()
        raise_http_exception(status.HTTP_500_INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", f"서버 오류가 발생했습니다: {str(e)}")


async def parse_claims_background(application_id: str, texts: list[dict]):
    """
    백그라운드에서 Claim 파싱을 실행하는 함수
    
    Args:
        application_id: Application ID
        texts: 지원서 텍스트 딕셔너리 리스트 [{"source_question": "Q1", "raw_text": "..."}, ...]
    """
    # 새로운 DB 세션 생성
    db = SessionLocal()
    try:
        logger.info(f"백그라운드 Claim 파싱 시작: application_id={application_id}")
        
        # 딕셔너리를 ApplicationTextInput으로 변환
        text_inputs = [
            ApplicationTextInput(
                source_question=SourceQuestion(text_dict["source_question"]),
                raw_text=text_dict["raw_text"]
            )
            for text_dict in texts
        ]
        
        # Claim 파싱 실행
        claim_parser = ClaimParserService(db)
        claims = await claim_parser.parse_claims(application_id, text_inputs)
        
        # 상태를 PARSED로 업데이트
        application = db.query(Application).filter(Application.id == application_id).first()
        if application:
            application.status = ApplicationStatus.PARSED
            db.commit()
            logger.info(f"Claim 파싱 완료: application_id={application_id}, claim_count={len(claims)}")
        else:
            logger.error(f"Application을 찾을 수 없습니다: application_id={application_id}")
            
    except Exception as e:
        logger.error(f"백그라운드 Claim 파싱 실패: application_id={application_id}, error={str(e)}", exc_info=True)
        # 에러 발생 시 상태를 ERROR로 업데이트 (필요시)
        try:
            application = db.query(Application).filter(Application.id == application_id).first()
            if application:
                # ApplicationStatus에 ERROR 상태가 있다면 사용, 없으면 PARSING 유지
                db.rollback()
        except Exception as rollback_error:
            logger.error(f"상태 업데이트 실패: {str(rollback_error)}")
    finally:
        db.close()

