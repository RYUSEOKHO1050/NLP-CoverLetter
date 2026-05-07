"""
Vector DB 서비스 모듈

FAISS 기반 Claim/Answer embedding 저장 및 유사도 계산을 수행합니다.
"""
import os
import pickle
import numpy as np
import faiss
from typing import List, Optional, Tuple
from sentence_transformers import SentenceTransformer
from app.core.config import settings


class VectorDBService:
    """
    FAISS 기반 Vector DB 서비스
    
    Claim과 Answer의 embedding을 저장하고 유사도를 계산합니다.
    """
    
    def __init__(self):
        """
        초기화
        
        Embedding 모델과 FAISS 인덱스를 초기화합니다.
        """
        self.embedding_model = None
        self.index = None
        self.metadata = {}
        self.dimension = 384
        self.index_path = settings.FAISS_INDEX_PATH
        self.metadata_path = settings.FAISS_METADATA_PATH
        self._initialize_model()
        self._load_or_create_index()
    
    def _initialize_model(self):
        """
        Embedding 모델 초기화
        
        한국어를 지원하는 sentence-transformers 모델을 로드합니다.
        """
        model_name = settings.EMBEDDING_MODEL
        self.embedding_model = SentenceTransformer(model_name)
        self.dimension = self.embedding_model.get_sentence_embedding_dimension()
    
    def _load_or_create_index(self):
        """
        FAISS 인덱스 로드 또는 생성
        
        기존 인덱스가 있으면 로드하고, 없으면 새로 생성합니다.
        """
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        
        if os.path.exists(self.index_path) and os.path.exists(self.metadata_path):
            self.index = faiss.read_index(self.index_path)
            with open(self.metadata_path, 'rb') as f:
                self.metadata = pickle.load(f)
        else:
            self.index = faiss.IndexFlatL2(self.dimension)
            self.metadata = {}
    
    def _save_index(self):
        """
        인덱스와 메타데이터 저장
        
        FAISS 인덱스와 메타데이터를 파일에 저장합니다.
        """
        faiss.write_index(self.index, self.index_path)
        with open(self.metadata_path, 'wb') as f:
            pickle.dump(self.metadata, f)
    
    def add_claim_embedding(
        self,
        claim_id: str,
        claim_text: str,
        application_id: str,
        claim_type: str,
        **kwargs
    ):
        """
        Claim embedding 추가
        
        Args:
            claim_id: Claim ID
            claim_text: Claim 원문
            application_id: Application ID
            claim_type: Claim 타입
            **kwargs: 추가 메타데이터
        """
        # 텍스트를 embedding으로 변환
        embedding = self.embedding_model.encode(claim_text, convert_to_numpy=True)
        embedding = embedding.reshape(1, -1).astype('float32')
        
        # FAISS 인덱스에 embedding 추가
        self.index.add(embedding)
        
        # 메타데이터 저장
        idx = self.index.ntotal - 1
        self.metadata[idx] = {
            "id": claim_id,
            "type": "claim",
            "text": claim_text,
            "application_id": application_id,
            "claim_type": claim_type,
            **kwargs
        }
        
        # 인덱스 및 메타데이터 파일 저장
        self._save_index()
    
    def add_answer_embedding(
        self,
        answer_id: str,
        answer_text: str,
        question_id: Optional[str],
        claim_id: str,
        stage: str,
        **kwargs
    ):
        """
        Answer embedding 추가
        
        Answer 텍스트를 embedding으로 변환하여 FAISS 인덱스에 저장합니다.
        
        Args:
            answer_id: Answer ID
            answer_text: Answer 원문 텍스트
            question_id: Question ID (선택사항)
            claim_id: Claim ID
            stage: 검증 단계 (Q1/Q2/Q3)
            **kwargs: 추가 메타데이터
        """
        # 텍스트를 embedding으로 변환
        embedding = self.embedding_model.encode(answer_text, convert_to_numpy=True)
        embedding = embedding.reshape(1, -1).astype('float32')
        
        # FAISS 인덱스에 embedding 추가
        self.index.add(embedding)
        
        # 메타데이터 저장
        idx = self.index.ntotal - 1
        self.metadata[idx] = {
            "id": answer_id,
            "type": "answer",
            "text": answer_text,
            "question_id": question_id,
            "claim_id": claim_id,
            "stage": stage,
            **kwargs
        }
        
        # 인덱스 및 메타데이터 파일 저장
        self._save_index()
    
    def search_similar(
        self,
        query_text: str,
        top_k: int = 5,
        filter_type: Optional[str] = None,
        filter_claim_id: Optional[str] = None
    ) -> List[Tuple[dict, float]]:
        """
        유사한 Claim/Answer 검색
        
        쿼리 텍스트와 유사한 Claim 또는 Answer를 검색합니다.
        
        Args:
            query_text: 검색 쿼리 텍스트
            top_k: 반환할 상위 k개 (기본값: 5)
            filter_type: 필터링할 타입 ("claim" 또는 "answer")
            filter_claim_id: 특정 claim_id로 필터링
        
        Returns:
            (metadata, distance) 튜플 리스트
        """
        if self.index.ntotal == 0:
            return []
        
        # 쿼리 텍스트를 embedding으로 변환
        query_embedding = self.embedding_model.encode(query_text, convert_to_numpy=True)
        query_embedding = query_embedding.reshape(1, -1).astype('float32')
        
        # 검색
        distances, indices = self.index.search(query_embedding, top_k)
        
        results = []
        for idx, dist in zip(indices[0], distances[0]):
            if idx == -1:  # FAISS가 -1을 반환하는 경우
                continue
            
            metadata = self.metadata.get(idx)
            if not metadata:
                continue
            
            # 필터링
            if filter_type and metadata.get("type") != filter_type:
                continue
            
            if filter_claim_id and metadata.get("claim_id") != filter_claim_id:
                continue
            
            results.append((metadata, float(dist)))
        
        return results
    
    def compute_text_similarity(self, text1: str, text2: str) -> float:
        """
        두 텍스트 간 코사인 유사도 계산
        
        Args:
            text1: 첫 번째 텍스트
            text2: 두 번째 텍스트
        
        Returns:
            유사도 점수 (0~1, 높을수록 유사)
        """
        embedding1 = self.embedding_model.encode(text1, convert_to_numpy=True)
        embedding2 = self.embedding_model.encode(text2, convert_to_numpy=True)
        
        # 코사인 유사도 계산
        similarity = np.dot(embedding1, embedding2) / (
            np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        )
        
        # 0~1 범위로 정규화 (코사인 유사도는 -1~1 범위)
        return float((similarity + 1) / 2)
    
    def compute_similarity(
        self,
        claim_id: str,
        answer_id: str
    ) -> Optional[float]:
        """
        Claim과 Answer 간 유사도 계산
        
        코사인 유사도를 사용하여 Claim과 Answer 간의 유사도를 계산합니다.
        
        Args:
            claim_id: Claim ID
            answer_id: Answer ID
        
        Returns:
            유사도 점수 (0~1, 높을수록 유사) 또는 None (존재하지 않는 경우)
        """
        # Claim과 Answer의 embedding 찾기
        claim_embedding = None
        answer_embedding = None
        
        # Claim과 Answer의 embedding 찾기
        for idx, metadata in self.metadata.items():
            if metadata.get("id") == claim_id and metadata.get("type") == "claim":
                claim_embedding = self.index.reconstruct(idx)
            elif metadata.get("id") == answer_id and metadata.get("type") == "answer":
                answer_embedding = self.index.reconstruct(idx)
        
        if claim_embedding is None or answer_embedding is None:
            return None
        
        # 코사인 유사도 계산
        similarity = np.dot(claim_embedding, answer_embedding) / (
            np.linalg.norm(claim_embedding) * np.linalg.norm(answer_embedding)
        )
        
        # 0~1 범위로 정규화 (코사인 유사도는 -1~1 범위)
        return float((similarity + 1) / 2)
    
    def get_claim_answer_similarity_stats(
        self,
        claim_id: str
    ) -> dict:
        """
        Claim과 모든 Answer 간 유사도 통계 조회
        
        특정 Claim에 대한 모든 Answer와의 유사도 통계를 계산합니다.
        
        Args:
            claim_id: Claim ID
        
        Returns:
            통계 정보 딕셔너리 (answer_count, avg_similarity, min_similarity, max_similarity)
        """
        similarities = []
        
        # 해당 Claim의 Answer들 찾기
        answer_ids = [
            metadata["id"]
            for metadata in self.metadata.values()
            if metadata.get("type") == "answer" and metadata.get("claim_id") == claim_id
        ]
        
        for answer_id in answer_ids:
            similarity = self.compute_similarity(claim_id, answer_id)
            if similarity is not None:
                similarities.append(similarity)
        
        if not similarities:
            return {
                "claim_id": claim_id,
                "answer_count": 0,
                "avg_similarity": None,
                "min_similarity": None,
                "max_similarity": None
            }
        
        return {
            "claim_id": claim_id,
            "answer_count": len(similarities),
            "avg_similarity": float(np.mean(similarities)),
            "min_similarity": float(np.min(similarities)),
            "max_similarity": float(np.max(similarities))
        }
    
    def detect_anomalies(
        self,
        claim_id: str,
        threshold: float = 0.3
    ) -> List[dict]:
        """
        이상 탐지
        
        Claim과 Answer 간 유사도가 임계값 이하인 경우를 탐지합니다.
        분석 및 연구 목적으로 사용됩니다.
        
        Args:
            claim_id: Claim ID
            threshold: 유사도 임계값 (기본값: 0.3)
        
        Returns:
            이상으로 판단된 Answer 정보 리스트
        """
        anomalies = []
        
        # 해당 Claim의 Answer들 찾기
        answer_metadatas = [
            metadata
            for metadata in self.metadata.values()
            if metadata.get("type") == "answer" and metadata.get("claim_id") == claim_id
        ]
        
        for answer_metadata in answer_metadatas:
            similarity = self.compute_similarity(claim_id, answer_metadata["id"])
            if similarity is not None and similarity < threshold:
                anomalies.append({
                    "answer_id": answer_metadata["id"],
                    "answer_text": answer_metadata.get("text", "")[:100],
                    "stage": answer_metadata.get("stage"),
                    "similarity": similarity,
                    "threshold": threshold
                })
        
        return anomalies


# Singleton instance
_vector_db_instance: Optional[VectorDBService] = None


def get_vector_db() -> VectorDBService:
    """
    Vector DB 서비스 싱글톤 인스턴스 반환
    
    전역에서 하나의 VectorDBService 인스턴스를 공유합니다.
    
    Returns:
        VectorDBService 인스턴스
    """
    global _vector_db_instance
    if _vector_db_instance is None:
        _vector_db_instance = VectorDBService()
    return _vector_db_instance

