"""
API 의존성 함수 모듈

공통으로 사용되는 의존성 함수들을 정의합니다.
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.application import Application
from app.models.claim import Claim
from app.schemas.common import ErrorResponse


def get_application_or_404(application_id: str, db: Session) -> Application:
    """
    Application 조회 또는 404 에러 발생
    
    Args:
        application_id: 조회할 Application ID
        db: 데이터베이스 세션
    
    Returns:
        Application 객체
    
    Raises:
        HTTPException: Application이 존재하지 않을 경우 404 에러
    """
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        error_response = ErrorResponse.create("APPLICATION_NOT_FOUND", "Application을 찾을 수 없습니다.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_response.dict()
        )
    return application


def get_claim_or_404(claim_id: str, db: Session) -> Claim:
    """
    Claim 조회 또는 404 에러 발생
    
    Args:
        claim_id: 조회할 Claim ID
        db: 데이터베이스 세션
    
    Returns:
        Claim 객체
    
    Raises:
        HTTPException: Claim이 존재하지 않을 경우 404 에러
    """
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        error_response = ErrorResponse.create("CLAIM_NOT_FOUND", "Claim을 찾을 수 없습니다.")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_response.dict()
        )
    return claim


def raise_http_exception(status_code: int, error_code: str, error_message: str):
    """
    HTTPException을 발생시키는 헬퍼 함수
    
    Args:
        status_code: HTTP 상태 코드
        error_code: 에러 코드
        error_message: 에러 메시지
    
    Raises:
        HTTPException: 지정된 에러 정보를 포함한 HTTPException
    """
    error_response = ErrorResponse.create(error_code, error_message)
    raise HTTPException(
        status_code=status_code,
        detail=error_response.dict()
    )

