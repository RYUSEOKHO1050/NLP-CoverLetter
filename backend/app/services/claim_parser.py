"""
Claim 파싱 서비스 모듈

파이프라인과 저장 로직을 연결하는 서비스 레이어입니다.

역할:
1. ClaimPipeline을 호출하여 Claim 추출 및 분류
2. 추출된 Claim을 PostgreSQL에 저장
3. Claim embedding을 Vector DB에 저장

파이프라인 자체는 순수 분류 로직만 수행하며, 저장은 이 서비스에서 처리합니다.
"""
from sqlalchemy.orm import Session
from app.schemas.application import ApplicationTextInput
from app.models.claim import Claim, ClaimType, ClaimSubType, SourceQuestion
from app.utils.uuid import generate_uuid
from app.services.vector_db import get_vector_db
from app.services.pipeline import ClaimPipeline


class ClaimParserService:
    """
    Claim 파싱 서비스
    
    파이프라인과 저장 로직을 연결하는 서비스 레이어입니다.
    
    주요 역할:
    1. **파이프라인 호출**: ClaimPipeline을 통해 Claim 추출 및 분류
    2. **데이터 변환**: 파이프라인 결과(Dict)를 Claim 모델 객체로 변환
    3. **PostgreSQL 저장**: Claim 객체를 PostgreSQL에 저장
    4. **Vector DB 저장**: Claim embedding을 FAISS 기반 Vector DB에 저장
    
    파이프라인 단계 (ClaimPipeline에서 수행):
    1. 문항 블록 생성
    2. 문장 분할
    3. Span 생성
    4. Embedding 배치 계산
    5. 각 Span 처리 (ClaimType/SubType 분류, Rule/Model Score 계산, Confidence 계산)
    6. Claim JSON 생성
    7. 상위 2개 Claim 선택
    """
    
    def __init__(self, db: Session):
        """
        초기화
        
        Args:
            db: 데이터베이스 세션
        """
        self.db = db
        self.vector_db = get_vector_db()
        self.pipeline = ClaimPipeline()
    
    async def parse_claims(
        self,
        application_id: str,
        texts: list[ApplicationTextInput]
    ) -> list[Claim]:
        """
        Claim 파싱 실행
        
        7단계 파이프라인을 통해 지원서 텍스트에서 Claim을 추출하고 분류합니다.
        추출된 Claim은 PostgreSQL과 Vector DB에 저장됩니다.
        
        Args:
            application_id: Application ID
            texts: 지원서 텍스트 리스트 (Q1/Q2/Q3)
        
        Returns:
            추출된 Claim 리스트 (confidence 기준 상위 2개)
        """
        # texts를 (source_question, raw_text) 튜플 리스트로 변환
        texts_tuples = [
            (text_input.source_question.value, text_input.raw_text)
            for text_input in texts
        ]
        
        # 파이프라인 실행하여 Claim 추출 (파인튜닝 모델 사용)
        claim_dicts = self.pipeline.process_from_texts(texts_tuples, provider="finetuned")
        
        # Claim 객체 생성 및 저장
        claims = []
        for claim_dict in claim_dicts:
            claim = Claim(
                id=generate_uuid(),
                application_id=application_id,
                raw_text=claim_dict['raw_text'],
                claim_type=claim_dict['claim_type'],
                sub_type=claim_dict['sub_type'],
                start_char=claim_dict['start_char'],
                end_char=claim_dict['end_char'],
                source_question=claim_dict['source_question'],
                confidence=claim_dict['confidence']
            )
            self.db.add(claim)
            claims.append(claim)
            
            # Vector DB에 Claim embedding 저장
            self.vector_db.add_claim_embedding(
                claim_id=claim.id,
                claim_text=claim.raw_text,
                application_id=application_id,
                claim_type=claim.claim_type.value
            )
        
        self.db.commit()
        return claims

