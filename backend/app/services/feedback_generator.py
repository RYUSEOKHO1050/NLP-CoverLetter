"""
피드백 생성 서비스 모듈

LLM 기반 상세 피드백 생성을 수행합니다.
OpenAI와 Gemini를 모두 지원하며, A/B 테스트를 위한 랜덤 선택 기능을 제공합니다.
"""
import logging
import random
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from openai import AsyncOpenAI
from pathlib import Path

from app.core.config import settings
from app.models.verification_result import ReasonCode

logger = logging.getLogger(__name__)

# 상수 정의
LLM_TEMPERATURE = 0.7  # LLM temperature 설정값
FEEDBACK_PROMPT_DIR = Path(__file__).parent.parent / "prompts" / "feedback"


class FeedbackGeneratorService:
    """
    피드백 생성 서비스
    
    검증 실패 케이스에 대한 LLM 기반 상세 피드백을 생성합니다.
    OpenAI와 Gemini를 모두 지원하며, A/B 테스트를 위한 랜덤 선택 기능을 제공합니다.
    """
    
    def __init__(self, db: Session, provider: Optional[str] = None):
        """
        초기화
        
        Args:
            db: 데이터베이스 세션
            provider: LLM 프로바이더 ("openai", "gemini", None). None이면 A/B 테스트를 위해 랜덤 선택
        """
        self.db = db
        
        # A/B 테스트: provider가 None이면 랜덤 선택
        if provider is None:
            self.provider = random.choice(["openai", "gemini"])
            logger.info(f"A/B 테스트: 랜덤으로 {self.provider} 선택됨")
        else:
            self.provider = provider.lower()
        
        # 모델 설정
        if self.provider == "openai":
            self.model = settings.LLM_MODEL if "gpt" in settings.LLM_MODEL.lower() else "gpt-4o-mini"
        elif self.provider == "gemini":
            self.model = settings.LLM_MODEL if "gemini" in settings.LLM_MODEL.lower() else "gemini-1.5-flash"
        else:
            raise ValueError(f"지원하지 않는 프로바이더: {self.provider}")
        
        # 시스템 프롬프트 로드
        self.system_prompt = self._load_system_prompt()
        
        # LLM 클라이언트 초기화
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다.")
            self.openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        elif self.provider == "gemini":
            if not settings.GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")
            try:
                import google.generativeai as genai
                genai.configure(api_key=settings.GEMINI_API_KEY)
                self.gemini_model = genai.GenerativeModel(self.model)
                self.genai_module = genai
            except ImportError:
                raise ImportError("google-generativeai 패키지가 설치되지 않았습니다.")
    
    def _load_system_prompt(self) -> str:
        """시스템 프롬프트 로드"""
        prompt_path = FEEDBACK_PROMPT_DIR / "system_prompt.md"
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"시스템 프롬프트 파일을 찾을 수 없습니다: {prompt_path}")
            return "당신은 채용 담당자를 위한 검증 피드백 생성 전문가입니다."
    
    def _load_template(self) -> str:
        """템플릿 로드"""
        template_path = FEEDBACK_PROMPT_DIR / "template.md"
        try:
            with open(template_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"템플릿 파일을 찾을 수 없습니다: {template_path}")
            return "{claim_text}\n{stage}\n{reason_code}\n{answer_text}"
    
    def _get_reason_code_description(self, reason_code: ReasonCode, stage: str) -> str:
        """ReasonCode에 대한 설명 반환"""
        descriptions = {
            ReasonCode.Q1_STRUCTURE_INSUFFICIENT: "구조 설명이 부족합니다. 시간적 흐름이나 인과관계가 명확하지 않습니다.",
            ReasonCode.Q1_QUESTION_MISMATCH: "질문에 대한 답변이 적절하지 않습니다. 질문의 의도와 답변이 일치하지 않습니다.",
            ReasonCode.Q2_ROLE_UNCLEAR: "역할 구분이 불명확합니다. 본인의 기여와 팀원/도구의 기여를 명확히 구분하지 못했습니다.",
            ReasonCode.Q2_SCOPE_MISSING: "기여 범위가 불명확합니다. 본인이 담당한 구체적인 업무 범위를 설명하지 못했습니다.",
            ReasonCode.Q3_NO_VERIFIABLE_TARGET: "검증 가능한 증거가 없습니다. 주장을 뒷받침할 수 있는 구체적인 증거나 측정 방식을 제시하지 못했습니다.",
        }
        return descriptions.get(reason_code, f"{stage} 단계에서 검증에 실패했습니다.")
    
    def _build_prompt(
        self,
        claim_text: str,
        stage: str,
        reason_code: ReasonCode,
        answer_text: str,
        question_text: Optional[str] = None,
        original_text: Optional[str] = None
    ) -> str:
        """프롬프트 생성"""
        template = self._load_template()
        reason_code_description = self._get_reason_code_description(reason_code, stage)
        
        return template.format(
            claim_text=claim_text,
            stage=stage,
            reason_code=reason_code.value,
            reason_code_description=reason_code_description,
            answer_text=answer_text,
            question_text=question_text or "(없음)",
            original_text=original_text or "(없음)"
        )
    
    async def generate_feedback(
        self,
        claim_text: str,
        stage: str,
        reason_code: ReasonCode,
        answer_text: str,
        question_text: Optional[str] = None,
        original_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        상세 피드백 생성
        
        Args:
            claim_text: Claim 원문
            stage: 검증 단계 (Q1, Q2, Q3)
            reason_code: 검증 실패 이유 코드
            answer_text: 지원자의 답변
            question_text: 질문 텍스트 (선택사항)
            original_text: 자소서 원문 (선택사항)
        
        Returns:
            피드백 정보 딕셔너리 (feedback, provider, model, token_count)
        """
        prompt = self._build_prompt(
            claim_text=claim_text,
            stage=stage,
            reason_code=reason_code,
            answer_text=answer_text,
            question_text=question_text,
            original_text=original_text
        )
        
        if self.provider == "openai":
            return await self._call_openai(prompt)
        elif self.provider == "gemini":
            return await self._call_gemini(prompt)
        else:
            raise ValueError(f"지원하지 않는 프로바이더: {self.provider}")
    
    async def _call_openai(self, prompt: str) -> Dict[str, Any]:
        """OpenAI API 호출"""
        try:
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=LLM_TEMPERATURE
            )
            
            feedback = response.choices[0].message.content
            token_count = response.usage.total_tokens if hasattr(response, 'usage') else None
            
            return {
                "feedback": feedback,
                "provider": "openai",
                "model": self.model,
                "token_count": token_count
            }
        except Exception as e:
            logger.error(f"OpenAI API 호출 실패: {str(e)}")
            raise
    
    async def _call_gemini(self, prompt: str) -> Dict[str, Any]:
        """Gemini API 호출"""
        try:
            import asyncio
            full_prompt = f"{self.system_prompt}\n\n{prompt}"
            
            # Gemini async 호출
            response = await asyncio.to_thread(
                self.gemini_model.generate_content,
                full_prompt
            )
            
            feedback = response.text
            
            # Gemini는 토큰 수 정보를 직접 제공하지 않음
            token_count = None
            
            return {
                "feedback": feedback,
                "provider": "gemini",
                "model": self.model,
                "token_count": token_count
            }
        except Exception as e:
            logger.error(f"Gemini API 호출 실패: {str(e)}")
            raise

