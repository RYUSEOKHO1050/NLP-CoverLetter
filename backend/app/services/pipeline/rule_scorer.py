"""
Rule Score 계산 모듈

질문 가능성을 수치화
평가 기준: 1. 구조 일관성, 2. 구체성 및 경계, 3. 검증 가능성
"""
from typing import Tuple, List
from app.services.pipeline.rules import (
    EXCLUDE_ENDING_RE,
    SOFT_PENALTY_RE,
    PROBLEM_RE,
    ACTION_RE,
    RESULT_RE,
    ROLE_RE,
    NUM_RE,
    PCT_RE,
    TIME_RE,
    ARTIFACT_RE,
)


class RuleScorer:
    """
    Rule Score 계산 클래스
    
    Span의 질문 가능성을 수치화하여 rule_score를 계산합니다.
    
    평가 기준:
    1. 구조 일관성 (0.35점): PROBLEM, ACTION, RESULT 중 2개 이상 발견
    2. 구체성 및 경계 (0.30점): ACTION 또는 ROLE 관련 키워드 발견
    3. 검증 가능성 (0.35점): 숫자, 퍼센트, 기간, 산출물 중 하나라도 발견
    
    추가 필터링:
    - 미래형/의지 어미 (문장 끝) 포함 시 0점
    - 경험/소감 어미 (문장 끝) 포함 시 약한 감점 (-0.5)
    """
    
    @staticmethod
    def calculate_score(span_text: str) -> float:
        """
        질문 가능성 rule_score 계산
        
        평가 기준:
        1. 구조 일관성 (0.35점): PROBLEM, ACTION, RESULT 중 2개 이상 발견
        2. 구체성 및 경계 (0.30점): ACTION 또는 ROLE 관련 키워드 발견
        3. 검증 가능성 (0.35점): 숫자, 퍼센트, 기간, 산출물 중 하나라도 발견
        
        Args:
            span_text: Span 텍스트
        
        Returns:
            rule_score (0~1)
        """
        score, _ = RuleScorer.calculate_score_with_details(span_text)
        return score
    
    @staticmethod
    def calculate_score_with_details(span_text: str) -> Tuple[float, List[str]]:
        """
        질문 가능성 rule_score 계산 (상세 정보 포함)
        
        평가 기준:
        1. 구조 일관성 (0.35점): PROBLEM, ACTION, RESULT 중 2개 이상 발견
        2. 구체성 및 경계 (0.30점): ACTION 또는 ROLE 관련 키워드 발견
        3. 검증 가능성 (0.35점): 숫자, 퍼센트, 기간, 산출물 중 하나라도 발견
        
        Args:
            span_text: Span 텍스트
        
        Returns:
            (rule_score, details) 튜플
            - rule_score: 점수 (0~1)
            - details: 점수 계산 상세 정보 리스트
        """
        text_s = span_text.strip()
        
        score = 0.0
        details = []
        
        # 하드 필터링: 미래형 어미가 보이면 즉시 0점 처리
        if EXCLUDE_ENDING_RE.search(text_s):
            return 0.0, ["excluded_by_future_intent"]
        
        # ---- 1. 구조 일관성 ----
        structure_hits = 0
        if PROBLEM_RE.search(span_text):
            structure_hits += 1
        if ACTION_RE.search(span_text):
            structure_hits += 1
        if RESULT_RE.search(span_text):
            structure_hits += 1
        
        if structure_hits >= 2:
            score += 0.35
            details.append("structure_consistent")
        
        # ---- 2. 구체성·경계 ----
        if ACTION_RE.search(span_text) or ROLE_RE.search(span_text):
            score += 0.30
            details.append("specific_action_or_role")
        
        # ---- 3. 검증 가능성 ----
        verification_hits = 0
        if NUM_RE.search(span_text):
            verification_hits += 1
        if PCT_RE.search(span_text):
            verification_hits += 1
        if TIME_RE.search(span_text):
            verification_hits += 1
        if ARTIFACT_RE.search(span_text):
            verification_hits += 1
        
        if verification_hits >= 1:
            score += 0.35
            details.append("verifiable")
        
        # 소프트 페널티: 소감형 어미는 점수를 크게 깎음
        if SOFT_PENALTY_RE.search(text_s):
            score -= 0.5
            details.append("penalty_emotion_learning")
        
        return max(0.0, min(score, 1.0)), details

