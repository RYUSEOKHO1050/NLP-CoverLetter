"""
Model Score 계산 모듈

Prototype similarity 기반으로 model_score를 계산합니다.
- Top-K 유사도 평균 방식 적용
- 점수 보정 (Calibration)
- 어미 필터링 (미래시제, 포부형)
"""
import re
import torch
from typing import Dict, List, Tuple, Optional
from app.models.claim import ClaimType, ClaimSubType
from app.services.pipeline.encoder import get_encoder
from app.services.pipeline.prototypes import PrototypeSeeds


class ModelScorer:
    """
    Model Score 계산 클래스
    
    Prototype similarity를 기반으로 claim_type과 sub_type에 대한
    model_score를 계산합니다.
    """
    
    # 미래시제/포부형 어미 패턴 (rule_score 0점 처리 대상)
    FUTURE_TENSE_PATTERNS = [
        r'겠습니다', r'겠어요', r'겠다', r'겠습니다\.',
        r'싶습니다', r'싶어요', r'싶다', r'싶습니다\.',
        r'좋겠습니다', r'좋겠어요', r'좋겠다',
        r'합니다\.', r'합니다$', r'합니다\s',
        r'할 것입니다', r'할 것입니다\.',
        r'하고 싶습니다', r'하고 싶어요',
    ]
    
    # 포부/다짐형 어미 패턴 (약한 감점 대상)
    ASPIRATION_PATTERNS = [
        r'느꼈습니다', r'느꼈어요', r'느꼈다',
        r'배웠습니다', r'배웠어요', r'배웠다',
        r'깨달았습니다', r'깨달았어요', r'깨달았다',
        r'알게 되었습니다', r'알게 되었어요',
        r'이해했습니다', r'이해했어요',
    ]
    
    def __init__(self, top_k: int = 3, calibration_threshold: float = 0.7, provider: Optional[str] = None):
        """
        ModelScorer 초기화
        
        Args:
            top_k: 유사도 계산 시 상위 K개 시드 사용 (기본값: 3)
            calibration_threshold: 보정 임계값 (기본값: 0.7)
            provider: 사용할 encoder provider ("baseline", "finetuned", None)
        """
        self.encoder = get_encoder(provider=provider)
        self.top_k = top_k
        self.calibration_threshold = calibration_threshold
        # 시드 문장 embedding 캐시 (초기화 시 미리 계산)
        self._seed_embeddings_cache: Dict[str, torch.Tensor] = {}
        self._initialize_seed_cache()
    
    def calculate_claim_type_scores(
        self,
        text: str,
        text_embedding: Optional[torch.Tensor] = None
    ) -> Dict[ClaimType, float]:
        """
        ClaimType에 대한 score distribution 계산
        
        Args:
            text: 입력 텍스트
            text_embedding: 이미 계산된 텍스트 embedding (선택사항, 재사용 시 성능 향상)
            
        Returns:
            ClaimType별 score 딕셔너리
        """
        # 어미 필터링: 미래시제/포부형이면 0점 반환
        if self._has_future_tense(text):
            return {ct: 0.0 for ct in ClaimType}
        
        # 텍스트 embedding 추출 (없으면 계산)
        if text_embedding is None:
            text_embedding = self.encoder.encode(text)
        
        # 각 ClaimType과의 유사도 계산
        scores = {}
        for claim_type in ClaimType:
            # Top-K 유사도 평균 방식
            similarity = self._top_k_similarity(
                text_embedding,
                claim_type,
                is_claim_type=True
            )
            scores[claim_type] = similarity
        
        # Calibration: 0.7 미만은 0점 처리
        scores = self._calibrate_scores(scores)
        
        return scores
    
    def calculate_sub_type_scores(
        self,
        text: str,
        text_embedding: Optional[torch.Tensor] = None
    ) -> Dict[ClaimSubType, float]:
        """
        SubType에 대한 score distribution 계산
        
        Args:
            text: 입력 텍스트
            text_embedding: 이미 계산된 텍스트 embedding (선택사항, 재사용 시 성능 향상)
            
        Returns:
            SubType별 score 딕셔너리
        """
        # 어미 필터링: 미래시제/포부형이면 0점 반환
        if self._has_future_tense(text):
            return {st: 0.0 for st in ClaimSubType}
        
        # 텍스트 embedding 추출 (없으면 계산)
        if text_embedding is None:
            text_embedding = self.encoder.encode(text)
        
        # 각 SubType과의 유사도 계산 (MIXED 제외)
        scores = {}
        for sub_type in ClaimSubType:
            if sub_type == ClaimSubType.MIXED:
                continue
            # Top-K 유사도 평균 방식
            similarity = self._top_k_similarity(
                text_embedding,
                sub_type,
                is_claim_type=False
            )
            scores[sub_type] = similarity
        
        # MIXED는 별도 처리 (다른 타입들의 평균으로 근사)
        if scores:
            avg_score = sum(scores.values()) / len(scores)
            scores[ClaimSubType.MIXED] = avg_score * 0.8  # 약간 낮게 설정
        
        # Calibration: 0.7 미만은 0점 처리
        scores = self._calibrate_scores(scores)
        
        return scores
    
    def _top_k_similarity(
        self,
        text_embedding: torch.Tensor,
        target_type,
        is_claim_type: bool
    ) -> float:
        """
        Top-K 유사도 평균 계산 (배치 최적화)
        
        Args:
            text_embedding: 텍스트 embedding
            target_type: ClaimType 또는 SubType
            is_claim_type: ClaimType 여부
            
        Returns:
            평균 유사도 점수
        """
        # 시드 문장 리스트 가져오기
        if is_claim_type:
            seeds = PrototypeSeeds.get_claim_type_seeds(target_type)
        else:
            seeds = PrototypeSeeds.get_sub_type_seeds(target_type)
        
        if not seeds:
            return 0.0
        
        # 캐시에서 시드 embedding 가져오기 (없으면 계산)
        if is_claim_type:
            cache_key = f"claim_type_{target_type.value}"
        else:
            cache_key = f"sub_type_{target_type.value}"
        
        if cache_key in self._seed_embeddings_cache:
            seed_embeddings = self._seed_embeddings_cache[cache_key]
        else:
            # 캐시에 없으면 계산 (초기화 시 누락된 경우)
            seed_embeddings = self.encoder.encode_batch(seeds)
            self._seed_embeddings_cache[cache_key] = seed_embeddings
        
        # 배치 유사도 계산 (정규화된 벡터이므로 내적)
        # text_embedding: (1, hidden_size), seed_embeddings: (num_seeds, hidden_size)
        # 결과: (1, num_seeds)
        similarities = torch.mm(text_embedding, seed_embeddings.t()).squeeze(0)
        
        # Top-K 평균
        top_k_values, _ = torch.topk(similarities, min(self.top_k, len(similarities)))
        
        if len(top_k_values) == 0:
            return 0.0
        
        return top_k_values.mean().item()
    
    def _calibrate_scores(self, scores: Dict) -> Dict:
        """
        점수 보정: 0.7 미만은 0점 처리
        
        Args:
            scores: 원본 점수 딕셔너리
            
        Returns:
            보정된 점수 딕셔너리
        """
        calibrated = {}
        for key, score in scores.items():
            if score < self.calibration_threshold:
                calibrated[key] = 0.0
            else:
                calibrated[key] = score
        
        return calibrated
    
    def _initialize_seed_cache(self):
        """
        모든 시드 문장의 embedding을 미리 계산하여 캐싱
        성능 최적화를 위해 초기화 시 한 번만 실행
        """
        from app.models.claim import ClaimType, ClaimSubType
        
        # ClaimType 시드 문장들 캐싱
        for claim_type in ClaimType:
            seeds = PrototypeSeeds.get_claim_type_seeds(claim_type)
            if seeds:
                cache_key = f"claim_type_{claim_type.value}"
                self._seed_embeddings_cache[cache_key] = self.encoder.encode_batch(seeds)
        
        # SubType 시드 문장들 캐싱
        for sub_type in ClaimSubType:
            if sub_type == ClaimSubType.MIXED:
                continue
            seeds = PrototypeSeeds.get_sub_type_seeds(sub_type)
            if seeds:
                cache_key = f"sub_type_{sub_type.value}"
                self._seed_embeddings_cache[cache_key] = self.encoder.encode_batch(seeds)
    
    def _has_future_tense(self, text: str) -> bool:
        """
        미래시제/포부형 어미 포함 여부 확인
        
        Args:
            text: 입력 텍스트
            
        Returns:
            미래시제/포부형 포함 여부
        """
        for pattern in self.FUTURE_TENSE_PATTERNS:
            if re.search(pattern, text):
                return True
        return False
    
    def has_aspiration_tense(self, text: str) -> bool:
        """
        포부/다짐형 어미 포함 여부 확인
        
        Args:
            text: 입력 텍스트
            
        Returns:
            포부/다짐형 포함 여부
        """
        for pattern in self.ASPIRATION_PATTERNS:
            if re.search(pattern, text):
                return True
        return False


# 싱글톤 인스턴스 (provider별로 분리)
_model_scorer_instances: Dict[Optional[str], ModelScorer] = {}


def get_model_scorer(provider: Optional[str] = None) -> ModelScorer:
    """
    ModelScorer 싱글톤 인스턴스 반환
    
    Args:
        provider: 사용할 encoder provider ("baseline", "finetuned", None)
    
    Returns:
        ModelScorer 인스턴스
    """
    global _model_scorer_instances
    if provider not in _model_scorer_instances:
        _model_scorer_instances[provider] = ModelScorer(provider=provider)
    return _model_scorer_instances[provider]

