"""
Claim 추출 파이프라인 메인 모듈

모델링 단계 구조에 따라 Claim을 추출하고 분류합니다.

파이프라인 단계:
1. 문항 블록 생성
2. 문장 분할
3. Span 생성
4. Embedding 배치 계산
5. 각 Span 처리 (분류 및 점수 계산)
6. Claim JSON 생성
7. confidence 기준 정렬 / 필터링
"""
from typing import List, Dict, Tuple, Optional
import torch
from app.services.pipeline.models import QuestionBlock, Span, SourceQuestionProb
from app.services.pipeline.question_processor import QuestionProcessor
from app.services.pipeline.sentence_splitter import SentenceSplitter
from app.services.pipeline.span_creator import SpanCreator
from app.services.pipeline.source_question_estimator import SourceQuestionEstimator
from app.services.pipeline.rule_scorer import RuleScorer
from app.services.pipeline.model_scorer import get_model_scorer
from app.services.pipeline.confidence import get_confidence_calculator
from app.models.claim import ClaimType, ClaimSubType, SourceQuestion


class ClaimPipeline:
    """
    Claim 추출 파이프라인
    
    7단계 파이프라인을 통해 자기소개서에서 Claim을 추출합니다.
    """
    
    def process_from_texts(
        self,
        texts: List[Tuple[str, str]],
        rule_weight: Optional[float] = None,
        model_weight: Optional[float] = None,
        provider: Optional[str] = None
    ) -> List[Dict]:
        """
        texts 리스트로부터 파이프라인 실행
        
        Args:
            texts: (source_question, raw_text) 튜플 리스트
            rule_weight: rule_score 가중치 (None이면 기본값 0.7 사용)
            model_weight: model_score 가중치 (None이면 기본값 0.3 사용)
            provider: 사용할 encoder provider ("baseline", "finetuned", None)
        
        Returns:
            Claim 딕셔너리 리스트 (confidence 기준 정렬, 상위 2개)
        """
        # 1단계: 문항 블록 생성
        question_blocks = QuestionProcessor.create_question_blocks_from_texts(texts)
        
        # 전체 텍스트 생성 (char 위치 계산용)
        raw_text = self._build_full_text(texts)
        
        # 2단계: 문장 분할
        sentence_blocks = SentenceSplitter.split_sentences(question_blocks)
        
        # 3단계: Span 생성
        spans = SpanCreator.create_spans(sentence_blocks, raw_text)
        
        # 4단계: 모든 span의 embedding을 배치로 한 번에 계산 (성능 최적화)
        model_scorer = get_model_scorer(provider=provider)
        span_texts = [span.span_text for span in spans]
        span_embeddings = model_scorer.encoder.encode_batch(span_texts)  # 배치 처리
        
        # 6단계: 각 span에 대해 분류 및 confidence 계산 (이미 계산된 embedding 사용)
        claims = []
        for i, span in enumerate(spans):
            claim = self._process_span(
                span, 
                raw_text, 
                question_blocks, 
                rule_weight, 
                model_weight,
                provider=provider,
                text_embedding=span_embeddings[i:i+1]  # 배치에서 해당 span의 embedding 추출
            )
            if claim:
                claims.append(claim)
        
        # 7단계: confidence 기준 정렬 후 상위 2개 선택
        claims_sorted = sorted(claims, key=lambda x: x['confidence'], reverse=True)
        return claims_sorted[:2]
    
    def _build_full_text(self, texts: List[Tuple[str, str]]) -> str:
        """
        전체 텍스트 생성
        
        여러 텍스트를 하나의 전체 텍스트로 결합합니다.
        
        Args:
            texts: (source_question, raw_text) 튜플 리스트
        
        Returns:
            결합된 전체 텍스트
        """
        full_text_parts = []
        for source_question, raw_text in texts:
            question_marker = f"{source_question}. "
            full_text_parts.append(f"{question_marker}{raw_text}")
        return "\n\n".join(full_text_parts)
    
    def _process_span(
        self,
        span: Span,
        raw_text: str,
        question_blocks: List[QuestionBlock],
        rule_weight: Optional[float] = None,
        model_weight: Optional[float] = None,
        provider: Optional[str] = None,
        text_embedding: Optional[torch.Tensor] = None
    ) -> Optional[Dict]:
        """
        6단계: Span 처리
        
        모델링 단계 구조에 따라 Claim을 추출하고 분류합니다.
        
        Args:
            span: Span 객체
            raw_text: 전체 텍스트
            question_blocks: 문항 블록 리스트
            rule_weight: rule_score 가중치 (None이면 기본값 사용)
            model_weight: model_score 가중치 (None이면 기본값 사용)
            provider: 사용할 encoder provider ("baseline", "finetuned", None)
            text_embedding: 이미 계산된 텍스트 embedding (배치 처리 시 사용, None이면 개별 계산)
        
        Returns:
            Claim 딕셔너리 또는 None
        """
        from app.services.pipeline.confidence import ConfidenceCalculator
        
        model_scorer = get_model_scorer(provider=provider)
        
        # ConfidenceCalculator 생성 (가중치 조정 가능)
        if rule_weight is not None and model_weight is not None:
            confidence_calculator = ConfidenceCalculator(rule_weight=rule_weight, model_weight=model_weight)
        else:
            confidence_calculator = get_confidence_calculator()
        
        # 1단계: Span 단위 encoder 통과 (raw_text → CLS embedding)
        # 배치로 계산된 embedding이 있으면 사용, 없으면 개별 계산
        if text_embedding is None:
            text_embedding = model_scorer.encoder.encode(span.span_text)
        
        # 2단계: claim_type 추론 (prototype similarity)
        claim_type_scores = model_scorer.calculate_claim_type_scores(
            span.span_text,
            text_embedding=text_embedding
        )
        
        # 3단계: sub_type 추론 (prototype similarity)
        sub_type_scores = model_scorer.calculate_sub_type_scores(
            span.span_text,
            text_embedding=text_embedding
        )
        
        # 최종 claim_type과 sub_type 결정 (argmax)
        claim_type = max(claim_type_scores.items(), key=lambda x: x[1])[0] if claim_type_scores else ClaimType.CAPABILITY
        sub_type = max(sub_type_scores.items(), key=lambda x: x[1])[0] if sub_type_scores else ClaimSubType.MIXED
        
        # 4단계: 질문 가능성 rule 점수 계산
        rule_score = RuleScorer.calculate_score(span.span_text)
        
        # 5단계: model_score 계산
        claim_type_max = max(claim_type_scores.values()) if claim_type_scores else 0.0
        sub_type_max = max(sub_type_scores.values()) if sub_type_scores else 0.0
        model_score = (claim_type_max + sub_type_max) / 2.0
        
        # 6단계: confidence 계산
        confidence = confidence_calculator.calculate(
            rule_score=rule_score,
            claim_type_scores=claim_type_scores,
            sub_type_scores=sub_type_scores
        )
        
        # SourceQuestion 확률 분포 추정
        question_block = None
        if span.question_block_index < len(question_blocks):
            question_block = question_blocks[span.question_block_index]
        source_question_prob = SourceQuestionEstimator.estimate_prob(
            span.span_text,
            question_block
        )
        
        # SourceQuestion 결정 (가장 높은 확률)
        source_question = max(
            [(SourceQuestion.Q1, source_question_prob.Q1),
             (SourceQuestion.Q2, source_question_prob.Q2),
             (SourceQuestion.Q3, source_question_prob.Q3)],
            key=lambda x: x[1]
        )[0]
        
        # 7단계: 최종 Claim output JSON 생성
        return {
            'span_id': span.span_id,
            'raw_text': span.span_text,
            'claim_type': claim_type,
            'sub_type': sub_type,
            'start_char': span.start_char,
            'end_char': span.end_char,
            'source_question': source_question,
            'confidence': confidence,
            'rule_score': rule_score,
            'model_score': model_score,
            'claim_type_scores': {k.value: v for k, v in claim_type_scores.items()},
            'sub_type_scores': {k.value: v for k, v in sub_type_scores.items()},
            'source_question_prob': {
                'Q1': source_question_prob.Q1,
                'Q2': source_question_prob.Q2,
                'Q3': source_question_prob.Q3
            },
            'rule_weight': confidence_calculator.rule_weight,
            'model_weight': confidence_calculator.model_weight
        }

