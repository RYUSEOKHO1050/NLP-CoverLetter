"""
애플리케이션 설정 관리 모듈

환경 변수를 통한 설정 관리를 담당합니다.
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os
from pathlib import Path


def find_env_file():
    """
    프로젝트 루트의 .env 파일을 찾습니다.
    
    먼저 루트의 .env를 찾고, 없으면 현재 디렉토리의 .env를 사용합니다.
    Docker 환경에서는 환경 변수를 직접 사용합니다.
    """
    # 현재 파일 위치에서 프로젝트 루트 찾기
    current_file = Path(__file__).resolve()
    # backend/app/core/config.py -> backend -> root
    project_root = current_file.parent.parent.parent.parent
    
    root_env = project_root / ".env"
    local_env = Path(".env")
    
    # 루트 .env가 있으면 사용, 없으면 현재 디렉토리 .env 사용
    if root_env.exists():
        return str(root_env)
    elif local_env.exists():
        return str(local_env)
    else:
        # Docker 환경에서는 환경 변수를 직접 사용
        return None


class Settings(BaseSettings):
    """
    애플리케이션 설정 클래스
    
    환경 변수에서 설정값을 읽어옵니다.
    """
    # 데이터베이스 설정
    DATABASE_URL: str
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    POSTGRES_DB: Optional[str] = None
    POSTGRES_PORT: Optional[str] = None
    
    # LLM API 설정
    OPENAI_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    LLM_PROVIDER: str = "openai"  # "openai" 또는 "gemini"
    LLM_MODEL: str = "gpt-4o-mini"  # OpenAI: "gpt-4o-mini", "gpt-5-mini" / Gemini: "gemini-3-flash-preview"
    
    # 애플리케이션 설정
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    BACKEND_PORT: Optional[str] = None
    CORS_ORIGINS: Optional[str] = None
    
    # Vector DB 설정
    FAISS_INDEX_PATH: str = "./data/faiss_index.bin"
    FAISS_METADATA_PATH: str = "./data/faiss_metadata.pkl"
    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    
    # RoBERTa 모델 A/B 테스트 설정
    ROBERTA_MODEL_AB_TEST: bool = False  # A/B 테스트 활성화 여부
    ROBERTA_MODEL_FINETUNED_PATH: str = "data/models/roberta_large_finetuned"  # 학습된 모델 경로
    ROBERTA_MODEL_BASELINE: str = "klue/roberta-large"  # 베이스라인 모델
    ROBERTA_MODEL_PROVIDER: Optional[str] = None  # "baseline" 또는 "finetuned", None이면 A/B 테스트 시 랜덤 선택
    
    # 검증 수치 설정
    # Q1 검증 수치
    VERIFY_Q1_MIN_LENGTH: int = 20
    VERIFY_Q1_ORIGINAL_SIM_TOO_HIGH: float = 0.96  # 너무 유사하면 반복으로 판단 (최적값: 0.96)
    VERIFY_Q1_CLAIM_SIM_TOO_HIGH: float = 0.96  # 너무 유사하면 반복으로 판단 (최적값: 0.96)
    VERIFY_Q1_ORIGINAL_SIM_TOO_LOW: float = 0.3  # 너무 다르면 모순으로 판단
    VERIFY_Q1_CLAIM_SIM_TOO_LOW: float = 0.4
    VERIFY_Q1_QUESTION_SIM_MIN: float = 0.4  # 질문과 답변 관련성
    VERIFY_Q1_LENGTH_RATIO_MIN: float = 1.0  # 답변이 Claim보다 구체적인지 (최적값: 1.0)
    
    # Q2 검증 수치
    VERIFY_Q2_MIN_LENGTH: int = 20
    VERIFY_Q2_Q1_SIM_MIN: float = 0.4  # Q1과 Q2 일관성
    VERIFY_Q2_Q1_SIM_MAX: float = 0.96  # Q1과 Q2 일관성 상한 (최적값: 0.96)
    VERIFY_Q2_CLAIM_SIM_MIN: float = 0.4  # Claim과 답변 일관성
    VERIFY_Q2_LENGTH_RATIO_MIN: float = 0.8  # Q2가 Q1의 최소 80% 길이
    
    # Q3 검증 수치
    VERIFY_Q3_MIN_LENGTH: int = 20
    VERIFY_Q3_Q2_SIM_MIN: float = 0.4  # Q2와 Q3 일관성
    VERIFY_Q3_CLAIM_SIM_MIN: float = 0.4  # Claim과 답변 일관성
    
    class Config:
        env_file = find_env_file()
        case_sensitive = True


# 전역 설정 인스턴스
settings = Settings()

# Vector DB 데이터 디렉토리 생성
os.makedirs(os.path.dirname(settings.FAISS_INDEX_PATH), exist_ok=True)

