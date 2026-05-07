"""
질문 생성 서비스 모듈

LLM 기반 Claim별 검증 질문 생성을 수행합니다.
"""
import asyncio
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from openai import AsyncOpenAI

from app.models.claim import Claim
from app.models.question_set import QuestionSet
from app.models.question import Question, QuestionStage
from app.utils.uuid import generate_uuid
from app.core.config import settings
from app.services.prompt_manager import PromptManager
from app.schemas.question_generation import QuestionOutput

logger = logging.getLogger(__name__)

# 상수 정의
PROMPT_VERSION = "v2.0"  # 프롬프트 버전
TOP_N_CLAIMS = 2  # 질문 생성할 상위 Claim 개수
LLM_TEMPERATURE = 0.7  # LLM temperature 설정값


class QuestionGeneratorService:
    """
    질문 생성 서비스
    
    Claim별로 Q1/Q2/Q3 검증 질문을 생성합니다.
    """
    
    def __init__(self, db: Session):
        """
        초기화
        
        Args:
            db: 데이터베이스 세션
        """
        self.db = db
        self.prompt_manager = PromptManager()
        
        # LLM 프로바이더 및 모델 설정
        self.provider = settings.LLM_PROVIDER.lower()
        self.model = settings.LLM_MODEL
        
        # 시스템 프롬프트 로드
        self.system_prompt = self.prompt_manager.get_system_prompt()
        
        # LLM 클라이언트 초기화
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다. 환경 변수를 확인해주세요.")
            self.openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        elif self.provider == "gemini":
            if not settings.GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다. 환경 변수를 확인해주세요.")
            try:
                import google.generativeai as genai
                genai.configure(api_key=settings.GEMINI_API_KEY)
                self.gemini_model = genai.GenerativeModel(self.model)
                self.genai_module = genai
            except ImportError:
                raise ImportError("google-generativeai 패키지가 설치되지 않았습니다. pip install google-generativeai를 실행하세요.")
        else:
            raise ValueError(f"지원하지 않는 LLM 프로바이더입니다: {self.provider}")
    
    async def generate_questions_for_claims(
        self,
        application_id: str,
        claims: List[Claim]
    ) -> int:
        """
        Claim별 질문 생성 실행
        
        confidence 기준으로 정렬 후 상위 n개 Claim에 대해
        Q1/Q2/Q3 검증 질문을 생성하고 저장합니다.
        
        Args:
            application_id: Application ID
            claims: 질문을 생성할 Claim 리스트
        
        Returns:
            생성된 질문 세트 개수
        
        Raises:
            ValueError: LLM API 키가 설정되지 않은 경우
            Exception: LLM API 호출 실패 시
        """
        # Confidence 기준 정렬 후 상위 N개 선택
        sorted_claims = sorted(claims, key=lambda x: x.confidence, reverse=True)
        top_n_claims = sorted_claims[:TOP_N_CLAIMS]
        
        question_set_count = 0
        
        for claim in top_n_claims:
            # QuestionSet 생성 및 저장
            question_set_id = generate_uuid()
            question_set = QuestionSet(
                id=question_set_id,
                claim_id=claim.id,
                generator=self.provider,
                prompt_version=PROMPT_VERSION
            )
            self.db.add(question_set)
            
            # LLM을 사용하여 질문 생성
            try:
                result = await self._generate_questions_with_llm(claim)
                
                if not result or not result.get("followup_questions"):
                    logger.warning(f"Claim {claim.id}에 대한 질문 생성 실패 또는 빈 결과")
                    continue
                
                # 생성된 질문 저장 (validation=True인 것만)
                for q_data in result["followup_questions"]:
                    if q_data.get("validation", False) and q_data.get("question"):
                        question = Question(
                            id=generate_uuid(),
                            question_set_id=question_set_id,
                            stage=QuestionStage(q_data["stage"]),
                            question_text=q_data["question"]
                        )
                        self.db.add(question)
                        logger.info(f"Generated {q_data['stage']} question for claim {claim.id}: {q_data['question'][:50]}...")
                    else:
                        logger.info(f"Skipped {q_data['stage']} question for claim {claim.id} (validation=False)")
                
                question_set_count += 1
            except Exception as e:
                logger.error(f"Claim {claim.id}에 대한 질문 생성 중 오류 발생: {str(e)}")
                # 오류 발생 시 다음 Claim 계속 처리
                continue
        
        self.db.commit()
        return question_set_count
    
    async def _generate_questions_with_llm(self, claim: Claim) -> Optional[Dict[str, Any]]:
        """
        LLM을 사용하여 Q1/Q2/Q3 질문 생성
        
        Args:
            claim: 질문을 생성할 Claim 객체
        
        Returns:
            QuestionOutput 형식의 딕셔너리 또는 None
        
        Raises:
            Exception: LLM API 호출 실패 시
        """
        # Claim 데이터 준비
        claim_data = {
            "claim_id": claim.id,
            "claim_type": claim.claim_type.value,
            "sub_type": claim.sub_type.value,
            "raw_text": claim.raw_text
        }
        
        # 프롬프트 생성
        full_prompt = self.prompt_manager.build_prompt(claim_data)
        
        logger.info(f"Generating questions for claim {claim.id} using {self.provider}")
        
        if self.provider == "openai":
            return await self._call_openai(full_prompt, claim.id)
        elif self.provider == "gemini":
            return await self._call_gemini(full_prompt, claim.id)
        else:
            raise ValueError(f"지원하지 않는 프로바이더: {self.provider}")
    
    async def _call_openai(self, prompt: str, claim_id: str) -> Optional[Dict[str, Any]]:
        """
        OpenAI API 호출
        
        Args:
            prompt: 생성된 프롬프트
            claim_id: Claim ID
        
        Returns:
            QuestionOutput 딕셔너리 또는 None
        """
        try:
            # OpenAI Structured Outputs API 호출
            # 최신 SDK에서는 chat.completions.create를 사용
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=LLM_TEMPERATURE
            )
            # JSON 응답 파싱
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            # QuestionOutput 형식으로 검증
            validated_result = QuestionOutput(**result)
            return validated_result.model_dump()
        except Exception as e:
            logger.error(f"OpenAI API 호출 실패 (claim_id: {claim_id}): {str(e)}")
            raise
    
    async def _call_gemini(self, prompt: str, claim_id: str) -> Optional[Dict[str, Any]]:
        """
        Gemini API 호출
        
        Args:
            prompt: 생성된 프롬프트
            claim_id: Claim ID
        
        Returns:
            QuestionOutput 딕셔너리 또는 None
        """
        try:
            # Gemini JSON Schema 정의
            # QuestionOutput Pydantic 모델과 동일한 구조 유지
            gemini_schema = {
                "type": "object",
                "properties": {
                    "claim_id": {"type": "string"},
                    "followup_questions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "stage": {"type": "string", "enum": ["Q1", "Q2", "Q3"]},
                                "validation": {"type": "boolean"},
                                "question": {"type": "string"},
                                "theory": {"type": "string"},
                                "focus": {"type": "string"},
                                "rationale": {"type": "string"}
                            },
                            "required": ["stage", "validation", "question", "theory", "focus", "rationale"]
                        }
                    }
                },
                "required": ["claim_id", "followup_questions"]
            }
            
            generation_config = self.genai_module.GenerationConfig(
                response_mime_type="application/json",
                response_schema=gemini_schema,
                temperature=LLM_TEMPERATURE
            )
            
            combined_prompt = self.system_prompt + "\n\n" + prompt
            
            # Gemini는 동기 호출이므로 asyncio로 래핑
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.gemini_model.generate_content(
                    combined_prompt,
                    generation_config=generation_config
                )
            )
            
            # JSON 파싱
            result = json.loads(response.text)
            return result
        except Exception as e:
            logger.error(f"Gemini API 호출 실패 (claim_id: {claim_id}): {str(e)}")
            raise
