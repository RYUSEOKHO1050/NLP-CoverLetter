"""
검증 서비스 모듈

Q1/Q2/Q3 단계별 검증 로직을 수행합니다.
벡터 유사도 기반 검증을 사용합니다.
"""
from sqlalchemy.orm import Session
from typing import Optional
from app.models.claim import Claim, SourceQuestion
from app.models.question_set import QuestionSet
from app.models.question import Question
from app.models.answer import Answer
from app.models.verification_result import VerificationResult, ReasonCode
from app.models.application import ApplicationStatus
from app.utils.uuid import generate_uuid
from app.services.vector_db import get_vector_db
from app.core.config import settings
from app.schemas.verification import VerificationParams


class VerificationService:
    """
    검증 서비스
    
    Claim별로 Q1/Q2/Q3 단계별 검증을 수행합니다.
    """
    
    def __init__(self, db: Session, params: Optional[VerificationParams] = None):
        """
        초기화
        
        Args:
            db: 데이터베이스 세션
            params: 검증 파라미터 (None이면 기본값 사용)
        """
        self.db = db
        self.vector_db = get_vector_db()
        self.params = params
        
        # 파라미터가 없으면 기본값 사용
        if params is None:
            self.params = VerificationParams()
    
    def _get_param(self, param_name: str, default_value):
        """
        파라미터 값 가져오기 (파라미터가 설정되어 있으면 사용, 없으면 기본값)
        
        Args:
            param_name: 파라미터 이름 (예: "q1_min_length")
            default_value: 기본값 (설정 파일에서 가져옴)
        
        Returns:
            파라미터 값
        """
        param_value = getattr(self.params, param_name, None)
        if param_value is not None:
            return param_value
        return default_value
    
    def _validate_answer_length(self, answer: str, min_length: Optional[int] = None) -> bool:
        """
        답변 길이 기본 검증
        
        Args:
            answer: 검증할 답변 텍스트
            min_length: 최소 길이 (None이면 기본값 사용)
        
        Returns:
            유효한 경우 True
        """
        if min_length is None:
            min_length = settings.VERIFY_Q1_MIN_LENGTH
        return answer and len(answer.strip()) >= min_length
    
    def _create_result_dict(
        self,
        q1_passed: Optional[bool] = None,
        q1_reason_code: Optional[ReasonCode] = None,
        q2_passed: Optional[bool] = None,
        q2_reason_code: Optional[ReasonCode] = None,
        q3_passed: Optional[bool] = None,
        q3_reason_code: Optional[ReasonCode] = None
    ) -> dict:
        """
        검증 결과 딕셔너리 생성 헬퍼
        
        Args:
            q1_passed, q2_passed, q3_passed: 각 단계 통과 여부
            q1_reason_code, q2_reason_code, q3_reason_code: 각 단계 이유 코드
        
        Returns:
            검증 결과 딕셔너리
        """
        return {
            "q1_passed": q1_passed,
            "q1_reason_code": q1_reason_code,
            "q2_passed": q2_passed,
            "q2_reason_code": q2_reason_code,
            "q3_passed": q3_passed,
            "q3_reason_code": q3_reason_code
        }
    
    async def verify_application(
        self,
        application_id: str,
        claims: list[Claim],
        question_sets: list[QuestionSet],
        params: Optional[VerificationParams] = None
    ):
        """
        Application 전체 검증 실행
        
        모든 Claim에 대해 Q1 → Q2 → Q3 순서로 검증을 수행합니다.
        모든 단계의 검증 결과를 저장합니다.
        
        Args:
            application_id: 검증할 Application ID
            claims: 검증할 Claim 리스트
            question_sets: Claim별 QuestionSet 리스트
            params: 검증 파라미터 (None이면 기본값 사용)
        """
        from app.models.application import Application
        
        # 파라미터가 전달되면 업데이트
        if params is not None:
            self.params = params
        
        for claim in claims:
            # 해당 Claim의 QuestionSet 찾기
            question_set = next(
                (qs for qs in question_sets if qs.claim_id == claim.id),
                None
            )
            
            if not question_set:
                continue
            
            # Q1 → Q2 → Q3 순서로 검증 실행
            result = await self.verify_claim(claim, question_set)
            
            # 검증 결과 저장 (stage별로 여러 row 저장)
            stages_results = [
                ("Q1", result.get("q1_passed"), result.get("q1_reason_code")),
                ("Q2", result.get("q2_passed"), result.get("q2_reason_code")),
                ("Q3", result.get("q3_passed"), result.get("q3_reason_code")),
            ]
            
            # 모든 단계의 결과를 저장 (FAIL 발생해도 계속 진행)
            for stage, passed, reason_code in stages_results:
                if passed is None:
                    continue
                
                verification_result = VerificationResult(
                    id=generate_uuid(),
                    application_id=application_id,
                    claim_id=claim.id,
                    stage=stage,
                    verdict="PASS" if passed else "FAIL",
                    reason_code=reason_code
                )
                self.db.add(verification_result)
        
        # Application 상태를 VERIFIED로 업데이트
        application = self.db.query(Application).filter(Application.id == application_id).first()
        if application:
            application.status = ApplicationStatus.VERIFIED
        
        self.db.commit()
    
    async def verify_claim(
        self,
        claim: Claim,
        question_set: QuestionSet
    ) -> dict:
        """
        단일 Claim 검증 실행
        
        Q1 → Q2 → Q3 순서로 검증을 수행합니다.
        모든 단계를 검증하고 각 단계의 결과를 반환합니다.
        
        Args:
            claim: 검증할 Claim 객체
            question_set: 해당 Claim의 QuestionSet
        
        Returns:
            검증 결과 딕셔너리 (q1_passed, q2_passed, q3_passed, reason_code 등)
        """
        # 질문과 답변 조회
        questions = self.db.query(Question).filter(
            Question.question_set_id == question_set.id
        ).order_by(Question.stage).all()
        
        # 생성된 질문 단계 확인
        generated_stages = {q.stage.value for q in questions}
        
        answers_dict = {}
        question_dict = {}
        for question in questions:
            answer = self.db.query(Answer).filter(
                Answer.application_id == claim.application_id,
                Answer.claim_id == claim.id,
                Answer.stage == question.stage
            ).first()
            if answer:
                answers_dict[question.stage.value] = answer.answer_text
                question_dict[question.stage.value] = question.question_text
        
        # Q1 검증 실행 (질문이 생성된 경우에만)
        q1_result = None
        if "Q1" in generated_stages:
            q1_result = self.verify_q1(claim, answers_dict.get("Q1", ""), question_dict.get("Q1", ""))
        
        # Q2 검증 실행 (질문이 생성된 경우에만)
        q2_result = None
        if "Q2" in generated_stages:
            q2_result = self.verify_q2(claim, answers_dict.get("Q2", ""), answers_dict.get("Q1", ""))
        
        # Q3 검증 실행 (질문이 생성된 경우에만)
        q3_result = None
        if "Q3" in generated_stages:
            q3_result = self.verify_q3(
                claim,
                answers_dict.get("Q3", ""),
                answers_dict.get("Q1", ""),
                answers_dict.get("Q2", "")
            )
        
        # 모든 단계의 결과 반환 (질문이 없는 단계는 None)
        return self._create_result_dict(
            q1_passed=q1_result["passed"] if q1_result else None,
            q1_reason_code=q1_result["reason_code"] if q1_result else None,
            q2_passed=q2_result["passed"] if q2_result else None,
            q2_reason_code=q2_result["reason_code"] if q2_result else None,
            q3_passed=q3_result["passed"] if q3_result else None,
            q3_reason_code=q3_result["reason_code"] if q3_result else None
        )
    
    def _get_original_text(self, application_id: str, source_question: SourceQuestion) -> str:
        """
        Application의 원문 텍스트 조회
        
        Args:
            application_id: Application ID
            source_question: 출처 질문 (Q1/Q2/Q3)
        
        Returns:
            원문 텍스트 (없으면 빈 문자열)
        """
        from app.models.application_text import ApplicationText
        
        app_text = self.db.query(ApplicationText).filter(
            ApplicationText.application_id == application_id,
            ApplicationText.source_question == source_question
        ).first()
        
        return app_text.raw_text if app_text else ""
    
    def verify_q1(self, claim: Claim, answer: str, question: str = "") -> dict:
        """
        Q1 검증: 구조 일관성 검증 (벡터 유사도 기반)
        
        검증 기준:
        1. 자소서 원문과 답변의 일관성
        2. Claim과 답변의 일관성
        3. 질문과 답변의 관련성
        4. 답변이 자소서보다 구체적인가?
        
        Args:
            claim: 검증할 Claim 객체
            answer: Q1 답변 텍스트
            question: Q1 질문 텍스트 (선택사항)
        
        Returns:
            검증 결과 딕셔너리 (passed: bool, reason_code: ReasonCode)
        """
        # 파라미터 가져오기
        min_length = self._get_param("q1_min_length", settings.VERIFY_Q1_MIN_LENGTH)
        original_sim_too_high = self._get_param("q1_original_sim_too_high", settings.VERIFY_Q1_ORIGINAL_SIM_TOO_HIGH)
        claim_sim_too_high = self._get_param("q1_claim_sim_too_high", settings.VERIFY_Q1_CLAIM_SIM_TOO_HIGH)
        original_sim_too_low = self._get_param("q1_original_sim_too_low", settings.VERIFY_Q1_ORIGINAL_SIM_TOO_LOW)
        claim_sim_too_low = self._get_param("q1_claim_sim_too_low", settings.VERIFY_Q1_CLAIM_SIM_TOO_LOW)
        question_sim_min = self._get_param("q1_question_sim_min", settings.VERIFY_Q1_QUESTION_SIM_MIN)
        length_ratio_min = self._get_param("q1_length_ratio_min", settings.VERIFY_Q1_LENGTH_RATIO_MIN)
        
        # 기본 필터링: 답변 길이 확인
        if not self._validate_answer_length(answer, min_length):
            return {
                "passed": False,
                "reason_code": ReasonCode.Q1_STRUCTURE_INSUFFICIENT
            }
        
        # 자소서 원문 조회
        original_text = self._get_original_text(claim.application_id, claim.source_question)
        if not original_text:
            original_text = claim.raw_text
        
        # 벡터 유사도 계산
        original_answer_sim = self.vector_db.compute_text_similarity(original_text, answer)
        claim_answer_sim = self.vector_db.compute_text_similarity(claim.raw_text, answer)
        question_answer_sim = self.vector_db.compute_text_similarity(question, answer) if question else 1.0
        
        # 유사도 기반 검증: 너무 유사하면 단순 반복으로 판단
        if original_answer_sim > original_sim_too_high or claim_answer_sim > claim_sim_too_high:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q1_STRUCTURE_INSUFFICIENT
            }
        
        # 유사도 기반 검증: 너무 다르면 모순으로 판단
        if original_answer_sim < original_sim_too_low or claim_answer_sim < claim_sim_too_low:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q1_STRUCTURE_INSUFFICIENT
            }
        
        # 질문과 답변 관련성 검증
        if question and question_answer_sim < question_sim_min:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q1_QUESTION_MISMATCH
            }
        
        # 정보 추가량 검증: 답변이 Claim보다 구체적인지 확인
        length_ratio = len(answer) / len(claim.raw_text) if len(claim.raw_text) > 0 else 1.0
        if length_ratio < length_ratio_min:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q1_STRUCTURE_INSUFFICIENT
            }
        
        return {
            "passed": True,
            "reason_code": ReasonCode.PASS
        }
    
    def verify_q2(self, claim: Claim, answer: str, q1_answer: str = "") -> dict:
        """
        Q2 검증: 구체성·경계 검증 (벡터 유사도 기반)
        
        검증 기준:
        1. Q1과 Q2의 일관성 - Q1이 있는 경우에만 수행
        2. Claim과 답변의 일관성
        3. 역할 경계 키워드 포함 여부
        4. 구체성 검증 (Q1이 있는 경우 길이 비교)
        
        Args:
            claim: 검증할 Claim 객체
            answer: Q2 답변 텍스트
            q1_answer: Q1 답변 텍스트 (선택사항, 없으면 독립 검증 수행)
        
        Returns:
            검증 결과 딕셔너리 (passed: bool, reason_code: ReasonCode)
        """
        # 파라미터 가져오기
        min_length = self._get_param("q2_min_length", settings.VERIFY_Q2_MIN_LENGTH)
        q1_sim_min = self._get_param("q2_q1_sim_min", settings.VERIFY_Q2_Q1_SIM_MIN)
        q1_sim_max = self._get_param("q2_q1_sim_max", settings.VERIFY_Q2_Q1_SIM_MAX)
        claim_sim_min = self._get_param("q2_claim_sim_min", settings.VERIFY_Q2_CLAIM_SIM_MIN)
        length_ratio_min = self._get_param("q2_length_ratio_min", settings.VERIFY_Q2_LENGTH_RATIO_MIN)
        
        # 기본 필터링: 답변 길이 확인
        if not self._validate_answer_length(answer, min_length):
            return {
                "passed": False,
                "reason_code": ReasonCode.Q2_ROLE_UNCLEAR
            }
        
        # Q1과 Q2의 일관성 검증 (Q1이 있는 경우에만 수행)
        if q1_answer:
            q1_q2_sim = self.vector_db.compute_text_similarity(q1_answer, answer)
            if q1_q2_sim < q1_sim_min or q1_q2_sim > q1_sim_max:
                return {
                    "passed": False,
                    "reason_code": ReasonCode.Q2_ROLE_UNCLEAR
                }
        
        # Claim과 답변의 일관성 검증
        claim_answer_sim = self.vector_db.compute_text_similarity(claim.raw_text, answer)
        if claim_answer_sim < claim_sim_min:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q2_ROLE_UNCLEAR
            }
        
        # 역할 경계 키워드 확인 (Q2의 핵심 목적)
        role_keywords = ['담당', '역할', '기여', '주도', '협업', '본인', '직접', '제가', '저는']
        if not any(kw in answer for kw in role_keywords):
            return {
                "passed": False,
                "reason_code": ReasonCode.Q2_ROLE_UNCLEAR
            }
        
        # 구체성 검증: Q1이 있는 경우에만 길이 비교
        if q1_answer and len(answer) < len(q1_answer) * length_ratio_min:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q2_SCOPE_MISSING
            }
        
        return {
            "passed": True,
            "reason_code": ReasonCode.PASS
        }
    
    def verify_q3(self, claim: Claim, answer: str, q1_answer: str = "", q2_answer: str = "") -> dict:
        """
        Q3 검증: 검증 가능성 검증 (벡터 유사도 기반)
        
        검증 기준:
        1. Q2와 Q3의 일관성 (Q2가 있는 경우)
        2. Claim과 답변의 일관성
        
        Args:
            claim: 검증할 Claim 객체
            answer: Q3 답변 텍스트
            q1_answer: Q1 답변 텍스트 (선택사항)
            q2_answer: Q2 답변 텍스트 (선택사항)
        
        Returns:
            검증 결과 딕셔너리 (passed: bool, reason_code: ReasonCode)
        """
        # 파라미터 가져오기
        min_length = self._get_param("q3_min_length", settings.VERIFY_Q3_MIN_LENGTH)
        q2_sim_min = self._get_param("q3_q2_sim_min", settings.VERIFY_Q3_Q2_SIM_MIN)
        claim_sim_min = self._get_param("q3_claim_sim_min", settings.VERIFY_Q3_CLAIM_SIM_MIN)
        
        # 기본 필터링: 답변 길이 확인
        if not self._validate_answer_length(answer, min_length):
            return {
                "passed": False,
                "reason_code": ReasonCode.Q3_NO_VERIFIABLE_TARGET
            }
        
        # Q2와 Q3의 일관성 검증
        if q2_answer:
            q2_q3_sim = self.vector_db.compute_text_similarity(q2_answer, answer)
            if q2_q3_sim < q2_sim_min:
                return {
                    "passed": False,
                    "reason_code": ReasonCode.Q3_NO_VERIFIABLE_TARGET
                }
        
        # Claim과 답변의 일관성 검증
        claim_answer_sim = self.vector_db.compute_text_similarity(claim.raw_text, answer)
        if claim_answer_sim < claim_sim_min:
            return {
                "passed": False,
                "reason_code": ReasonCode.Q3_NO_VERIFIABLE_TARGET
            }
        
        return {
            "passed": True,
            "reason_code": ReasonCode.PASS
        }
