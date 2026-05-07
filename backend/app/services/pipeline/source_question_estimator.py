"""
SourceQuestion 확률 추정 모듈
"""
from typing import Optional
from app.services.pipeline.models import QuestionBlock, SourceQuestionProb


class SourceQuestionEstimator:
    """
    SourceQuestion 확률 추정 클래스
    
    Span이 어떤 문항(Q1/Q2/Q3)에서 나왔을 가능성이 높은지
    확률 분포를 추정합니다.
    """
    
    @staticmethod
    def estimate_prob(
        span_text: str,
        question_block: Optional[QuestionBlock] = None
    ) -> SourceQuestionProb:
        """
        source_question 확률 분포 추정
        
        Args:
            span_text: Span 텍스트
            question_block: 소속 문항 블록 (있는 경우)
        
        Returns:
            SourceQuestionProb 객체
        """
        text_lower = span_text.lower()
        
        # 문항 블록에서 source_question 정보 추출 (있는 경우)
        question_hint = SourceQuestionEstimator._extract_question_hint(question_block)
        
        # Q1 키워드 (동기, 목표, 희망 등)
        q1_keywords = ['동기', '목표', '희망', '원함', '하고 싶', '의지', '바람', '소망', '기대']
        q1_score = sum(1 for kw in q1_keywords if kw in text_lower)
        if question_hint == 'Q1':
            q1_score += 2  # 문항 정보가 있으면 가중치 추가
        
        # Q2 키워드 (능력, 경험, 수행 등)
        q2_keywords = ['능력', '경험', '수행', '완료', '구현', '개발', '설계', '작업', '업무', '프로젝트']
        q2_score = sum(1 for kw in q2_keywords if kw in text_lower)
        if question_hint == 'Q2':
            q2_score += 2
        
        # Q3 키워드 (결과, 성과, 효과 등)
        q3_keywords = ['결과', '성과', '효과', '향상', '증가', '개선', '달성', '성공', '만족']
        q3_score = sum(1 for kw in q3_keywords if kw in text_lower)
        if question_hint == 'Q3':
            q3_score += 2
        
        # 정규화하여 확률 분포 생성
        total_score = q1_score + q2_score + q3_score + 1  # +1은 스무딩
        q1_prob = (q1_score + 0.33) / (total_score + 1)
        q2_prob = (q2_score + 0.33) / (total_score + 1)
        q3_prob = (q3_score + 0.33) / (total_score + 1)
        
        # 정규화
        total_prob = q1_prob + q2_prob + q3_prob
        return SourceQuestionProb(
            Q1=q1_prob / total_prob,
            Q2=q2_prob / total_prob,
            Q3=q3_prob / total_prob
        )
    
    @staticmethod
    def _extract_question_hint(question_block: Optional[QuestionBlock]) -> Optional[str]:
        """
        문항 블록에서 질문 힌트 추출
        
        문항 블록의 질문 텍스트에서 힌트를 추출합니다.
        
        Args:
            question_block: 문항 블록 (선택사항)
        
        Returns:
            추출된 힌트 문자열 또는 None
        """
        if not question_block:
            return None
        
        question_text_lower = question_block.question_text.lower()
        if 'q1' in question_text_lower or '1.' in question_text_lower:
            return 'Q1'
        elif 'q2' in question_text_lower or '2.' in question_text_lower:
            return 'Q2'
        elif 'q3' in question_text_lower or '3.' in question_text_lower:
            return 'Q3'
        return None

