"""
Prototype 시드 문장 모듈

claim_type과 sub_type 분류를 위한 대표 시드 문장들을 제공합니다.
"""
from app.services.pipeline.prototypes.seeds import (
    CLAIM_TYPE_SEEDS,
    SUB_TYPE_SEEDS,
)
from app.models.claim import ClaimType, ClaimSubType
from typing import List

__all__ = ['PrototypeSeeds', 'CLAIM_TYPE_SEEDS', 'SUB_TYPE_SEEDS']


class PrototypeSeeds:
    """
    Prototype 시드 문장 관리 클래스
    
    각 타입별로 시드 문장을 제공합니다.
    """
    
    @classmethod
    def get_claim_type_seeds(cls, claim_type: ClaimType) -> List[str]:
        """
        ClaimType에 대한 시드 문장 리스트 반환
        
        Args:
            claim_type: ClaimType enum
            
        Returns:
            시드 문장 리스트
        """
        return CLAIM_TYPE_SEEDS.get(claim_type.value, [])
    
    @classmethod
    def get_sub_type_seeds(cls, sub_type: ClaimSubType) -> List[str]:
        """
        SubType에 대한 시드 문장 리스트 반환
        
        Args:
            sub_type: ClaimSubType enum
            
        Returns:
            시드 문장 리스트
        """
        return SUB_TYPE_SEEDS.get(sub_type.value, [])

