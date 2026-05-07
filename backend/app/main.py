"""
FastAPI 애플리케이션 진입점

메인 애플리케이션 설정 및 라우터 등록을 담당합니다.
"""
import json
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api import applications, questions, answers, verification, claims
from app.schemas.common import ErrorResponse


class UTF8JSONResponse(JSONResponse):
    """UTF-8 인코딩을 지원하는 JSON 응답 클래스"""
    
    def render(self, content: any) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=False,
            indent=None,
            separators=(",", ":"),
        ).encode("utf-8")

# Create FastAPI app instance
app = FastAPI(
    title="자소서 검증 시스템 API",
    description="""
    ## Claim 기반 자소서 검증 시스템 API
    
    이 API는 지원서(자소서)를 검증하는 시스템입니다.
    
    ### 주요 기능
    
    1. **지원서 제출**: Q1/Q2/Q3 지원서 텍스트를 제출하고 Claim을 추출합니다.
    2. **질문 생성**: 추출된 Claim에 대한 검증 질문을 생성합니다.
    3. **답변 제출**: 생성된 질문에 대한 답변을 제출합니다.
    4. **검증 실행**: 답변을 기반으로 Claim의 검증을 수행합니다.
    5. **결과 조회**: 검증 결과를 조회합니다.
    6. **상세 피드백**: 검증 실패 케이스에 대한 LLM 기반 상세 피드백을 생성합니다.
    
    ### API 흐름
    
    1. `POST /applications` - 지원서 제출 및 Claim 파싱
    2. `GET /applications/{application_id}/claims` - 파싱된 Claim 조회
    3. `POST /applications/{application_id}/questions` - 질문 생성
    4. `GET /applications/{application_id}/questions` - 질문 조회
    5. `POST /answers` - 답변 제출 (각 Claim의 Q1/Q2/Q3에 대해 반복)
    6. `POST /applications/{application_id}/verify` - 검증 실행
    7. `GET /applications/{application_id}/result` - 검증 결과 조회
    8. `POST /applications/{application_id}/feedback/detailed` - 상세 피드백 생성 (검증 실패 시)
    9. `GET /health` - 헬스 체크
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    default_response_class=UTF8JSONResponse
)

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Restrict to specific domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(applications.router)
app.include_router(questions.router)
app.include_router(answers.router)
app.include_router(verification.router)
app.include_router(claims.router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    전역 예외 핸들러
    
    처리되지 않은 모든 예외를 캐치하여 에러 응답을 반환합니다.
    
    Args:
        request: 요청 객체
        exc: 발생한 예외
    
    Returns:
        JSONResponse: 에러 응답
    """
    error_response = ErrorResponse.create("INTERNAL_ERROR", f"서버 오류가 발생했습니다: {str(exc)}")
    return UTF8JSONResponse(
        status_code=500,
        content=error_response.dict()
    )


@app.get(
    "/health",
    summary="헬스 체크",
    description="애플리케이션의 상태를 확인하는 엔드포인트입니다.",
    response_description="서버 상태 정보",
    tags=["health"]
)
async def health_check():
    """
    헬스 체크 엔드포인트
    
    애플리케이션 상태를 확인합니다.
    
    Returns:
        상태 정보 딕셔너리
    """
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
