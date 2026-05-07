"""
Confidence 계산 모듈

rule_score와 model_score를 결합하여 최종 confidence를 계산합니다.
- rule_score 가중치: 70%
- model_score 가중치: 30%
- Gated Logic: rule_score가 0이면 최종 confidence도 0
"""
from typing import Dict
from app.models.claim import ClaimType, ClaimSubType


class ConfidenceCalculator:
    """
    Confidence 계산 클래스
    
    rule_score와 model_score를 가중 평균하여 최종 confidence를 계산합니다.
    """
    
    def __init__(
        self,
        rule_weight: float = 0.7,
        model_weight: float = 0.3
    ):
        """
        ConfidenceCalculator 초기화
        
        Args:
            rule_weight: rule_score 가중치 (기본값: 0.7)
            model_weight: model_score 가중치 (기본값: 0.3)
        """
        self.rule_weight = rule_weight
        self.model_weight = model_weight
        
        # 가중치 합이 1인지 확인
        assert abs(rule_weight + model_weight - 1.0) < 1e-6, \
            f"가중치 합이 1이어야 합니다. (rule_weight={rule_weight}, model_weight={model_weight})"
    
    def calculate(
        self,
        rule_score: float,
        claim_type_scores: Dict[ClaimType, float],
        sub_type_scores: Dict[ClaimSubType, float]
    ) -> float:
        """
        최종 confidence 계산
        
        Args:
            rule_score: Rule score (0~1)
            claim_type_scores: ClaimType별 score distribution
            sub_type_scores: SubType별 score distribution
        
        Returns:
            최종 confidence (0~1)
        """
        # Gated Logic: rule_score가 0이면 최종 confidence도 0
        if rule_score == 0.0:
            return 0.0
        
        # Model score 계산: claim_type과 sub_type의 max score 평균
        claim_type_max = max(claim_type_scores.values()) if claim_type_scores else 0.0
        sub_type_max = max(sub_type_scores.values()) if sub_type_scores else 0.0
        
        model_score = (claim_type_max + sub_type_max) / 2.0
        
        # 가중 평균
        confidence = (
            self.rule_weight * rule_score +
            self.model_weight * model_score
        )
        
        return min(1.0, max(0.0, confidence))
    
    def calculate_with_margins(
        self,
        rule_score: float,
        claim_type_scores: Dict[ClaimType, float],
        sub_type_scores: Dict[ClaimSubType, float],
        use_margin: bool = True,
        margin_weight: float = 0.2
    ) -> float:
        """
        최종 confidence 계산 (margin 포함 옵션)
        
        Args:
            rule_score: Rule score (0~1)
            claim_type_scores: ClaimType별 score distribution
            sub_type_scores: SubType별 score distribution
            use_margin: margin 사용 여부 (기본값: True)
            margin_weight: margin 가중치 (기본값: 0.2)
        
        Returns:
            최종 confidence (0~1)
        """
        # Gated Logic: rule_score가 0이면 최종 confidence도 0
        if rule_score == 0.0:
            return 0.0
        
        # Model score 계산
        claim_type_max = max(claim_type_scores.values()) if claim_type_scores else 0.0
        sub_type_max = max(sub_type_scores.values()) if sub_type_scores else 0.0
        
        model_score = (claim_type_max + sub_type_max) / 2.0
        
        # Margin 계산 (선택적)
        margin_bonus = 0.0
        if use_margin:
            # claim_type margin: 1등과 2등의 차이
            claim_type_sorted = sorted(claim_type_scores.values(), reverse=True)
            if len(claim_type_sorted) >= 2:
                claim_type_margin = claim_type_sorted[0] - claim_type_sorted[1]
            else:
                claim_type_margin = 0.0
            
            # sub_type margin: 1등과 2등의 차이
            sub_type_sorted = sorted(sub_type_scores.values(), reverse=True)
            if len(sub_type_sorted) >= 2:
                sub_type_margin = sub_type_sorted[0] - sub_type_sorted[1]
            else:
                sub_type_margin = 0.0
            
            avg_margin = (claim_type_margin + sub_type_margin) / 2.0
            margin_bonus = avg_margin * margin_weight
        
        # 가중 평균 (margin 포함)
        confidence = (
            self.rule_weight * rule_score +
            self.model_weight * model_score +
            margin_bonus
        )
        
        return min(1.0, max(0.0, confidence))


# 싱글톤 인스턴스
_confidence_calculator_instance: ConfidenceCalculator = None


def get_confidence_calculator() -> ConfidenceCalculator:
    """
    ConfidenceCalculator 싱글톤 인스턴스 반환
    
    Returns:
        ConfidenceCalculator 인스턴스
    """
    global _confidence_calculator_instance
    if _confidence_calculator_instance is None:
        _confidence_calculator_instance = ConfidenceCalculator()
    return _confidence_calculator_instance

