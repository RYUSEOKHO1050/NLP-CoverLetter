"""
Encoder 모듈

klue/roberta-large 모델을 사용하여 텍스트를 CLS embedding 벡터로 변환합니다.
A/B 테스트를 통해 베이스라인 모델과 학습된 모델을 비교할 수 있습니다.
"""
import os
import random
import torch
import torch.nn.functional as F
from typing import Optional
from pathlib import Path
from transformers import AutoModel, AutoTokenizer
from app.core.config import settings


class RoBERTaEncoder:
    """
    KLUE RoBERTa Large 기반 Encoder
    
    텍스트를 CLS embedding 벡터로 변환합니다.
    """
    
    def __init__(self, model_name: Optional[str] = None):
        """
        Encoder 초기화
        
        Args:
            model_name: 사용할 모델 이름 또는 경로
                       - None: 환경 변수 ROBERTA_MODEL_PATH 또는 기본값 사용
                       - "klue/roberta-large": 기본 모델 (Hugging Face Hub)
                       - "data/models/roberta_large_finetuned": 학습된 모델 경로
        """
        if model_name is None:
            # 환경 변수 확인 또는 기본값 사용
            model_name = os.getenv(
                "ROBERTA_MODEL_PATH",
                "klue/roberta-large"
            )
        
        # 상대 경로인 경우 프로젝트 루트 기준으로 절대 경로 변환
        if not model_name.startswith(("/", "http")) and not ":" in model_name:
            # Hugging Face Hub 모델이 아닌 경우 (로컬 경로)
            current_file = Path(__file__).resolve()
            # backend/app/services/pipeline/encoder.py -> backend -> root
            project_root = current_file.parent.parent.parent.parent
            model_path = project_root / model_name
            if model_path.exists():
                model_name = str(model_path)
        
        self.model_name = model_name
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name)
        self.model.eval()  # 평가 모드
        
        # GPU 사용 가능 시 GPU로 이동
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
    
    def encode(self, text: str, normalize: bool = True) -> torch.Tensor:
        """
        텍스트를 embedding으로 변환
        
        Args:
            text: 입력 텍스트
            normalize: L2 정규화 여부 (기본값: True)
            
        Returns:
            CLS token embedding 텐서 (정규화됨)
        """
        # 토크나이징
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True
        ).to(self.device)
        
        # Embedding 추출
        with torch.no_grad():
            outputs = self.model(**inputs)
            # [CLS] 토큰의 embedding 사용
            embedding = outputs.last_hidden_state[:, 0, :].cpu()
            
            # L2 정규화
            if normalize:
                embedding = F.normalize(embedding, p=2, dim=1)
        
        return embedding
    
    def encode_batch(self, texts: list[str], normalize: bool = True) -> torch.Tensor:
        """
        여러 텍스트를 배치로 처리하여 embedding 추출
        
        Args:
            texts: 입력 텍스트 리스트
            normalize: L2 정규화 여부 (기본값: True)
            
        Returns:
            Embedding 텐서 (batch_size, hidden_size)
        """
        # 배치 토크나이징
        inputs = self.tokenizer(
            texts,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True
        ).to(self.device)
        
        # Embedding 추출
        with torch.no_grad():
            outputs = self.model(**inputs)
            # [CLS] 토큰의 embedding 사용
            embeddings = outputs.last_hidden_state[:, 0, :].cpu()
            
            # L2 정규화
            if normalize:
                embeddings = F.normalize(embeddings, p=2, dim=1)
        
        return embeddings


# 싱글톤 인스턴스 (베이스라인과 학습된 모델)
_baseline_encoder_instance: Optional[RoBERTaEncoder] = None
_finetuned_encoder_instance: Optional[RoBERTaEncoder] = None


def get_encoder(provider: Optional[str] = None) -> RoBERTaEncoder:
    """
    Encoder 인스턴스 반환 (A/B 테스트 지원)
    
    Args:
        provider: 사용할 모델 ("baseline", "finetuned", None)
                 - None: 설정에 따라 자동 선택 (A/B 테스트 또는 기본값)
                 - "baseline": 베이스라인 모델 사용
                 - "finetuned": 학습된 모델 사용
    
    Returns:
        RoBERTaEncoder 인스턴스
    """
    global _baseline_encoder_instance, _finetuned_encoder_instance
    
    # A/B 테스트가 활성화된 경우
    if settings.ROBERTA_MODEL_AB_TEST:
        # provider가 명시되지 않은 경우 설정 또는 랜덤 선택
        if provider is None:
            provider = settings.ROBERTA_MODEL_PROVIDER
            if provider is None:
                # 랜덤 선택 (50:50)
                provider = random.choice(["baseline", "finetuned"])
        
        if provider == "baseline":
            if _baseline_encoder_instance is None:
                _baseline_encoder_instance = RoBERTaEncoder(
                    model_name=settings.ROBERTA_MODEL_BASELINE
                )
            return _baseline_encoder_instance
        elif provider == "finetuned":
            if _finetuned_encoder_instance is None:
                _finetuned_encoder_instance = RoBERTaEncoder(
                    model_name=settings.ROBERTA_MODEL_FINETUNED_PATH
                )
            return _finetuned_encoder_instance
        else:
            raise ValueError(f"지원하지 않는 provider: {provider}")
    
    # A/B 테스트가 비활성화된 경우
    # provider가 명시된 경우 해당 모델 사용, 없으면 기본값 사용
    if provider is None:
        model_name = os.getenv(
            "ROBERTA_MODEL_PATH",
            settings.ROBERTA_MODEL_BASELINE
        )
        # 싱글톤 인스턴스 반환 (기존 방식)
        if _baseline_encoder_instance is None:
            _baseline_encoder_instance = RoBERTaEncoder(model_name=model_name)
        return _baseline_encoder_instance
    elif provider == "baseline":
        if _baseline_encoder_instance is None:
            _baseline_encoder_instance = RoBERTaEncoder(
                model_name=settings.ROBERTA_MODEL_BASELINE
            )
        return _baseline_encoder_instance
    elif provider == "finetuned":
        if _finetuned_encoder_instance is None:
            _finetuned_encoder_instance = RoBERTaEncoder(
                model_name=settings.ROBERTA_MODEL_FINETUNED_PATH
            )
        return _finetuned_encoder_instance
    else:
        raise ValueError(f"지원하지 않는 provider: {provider}")

