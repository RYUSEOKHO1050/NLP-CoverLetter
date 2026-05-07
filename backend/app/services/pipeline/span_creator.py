"""
Span 생성 모듈

문제-행동-결과 묶기, 지시어 의존 처리 등을 수행
"""
import re
from typing import List, Tuple
from app.services.pipeline.models import QuestionBlock, Span


class SpanCreator:
    """
    Span 생성 클래스
    
    문제-행동-결과 묶기, 지시어 의존 처리 등을 수행하여
    문장들을 의미 있는 단위로 묶어 Span을 생성합니다.
    """
    
    @staticmethod
    def create_spans(
        sentence_blocks: List[Tuple[QuestionBlock, List[Tuple[str, int, int]]]],
        raw_text: str
    ) -> List[Span]:
        """
        Span 생성
        
        문제-행동-결과 묶기, 지시어 의존 처리 등을 수행합니다.
        
        Args:
            sentence_blocks: 문장 블록 리스트
            raw_text: 전체 텍스트
        
        Returns:
            Span 리스트
        """
        spans = []
        span_id_counter = 0
        
        for block_idx, (question_block, sentences) in enumerate(sentence_blocks):
            if not sentences:
                continue
            
            i = 0
            while i < len(sentences):
                span_sentences = [sentences[i]]
                i += 1
                
                # 문제-행동-결과 묶기
                while i < len(sentences):
                    current_sentence = sentences[i][0]
                    prev_sentence = span_sentences[-1][0]
                    
                    should_merge = False
                    
                    # (1) 문제-행동-결과 패턴 확인
                    if SpanCreator._is_problem_action_result_pattern(prev_sentence, current_sentence):
                        should_merge = True
                    
                    # (2) 지시어/대명사 의존 확인
                    elif SpanCreator._has_reference_pronoun(current_sentence):
                        should_merge = True
                    
                    # (3) 링크/자료 제시 문항 처리
                    elif SpanCreator._is_link_or_material_sentence(current_sentence):
                        # 앞/뒤 문장과 함께 묶기 (최대 3문장)
                        if len(span_sentences) < 3:
                            should_merge = True
                    
                    if should_merge:
                        span_sentences.append(sentences[i])
                        i += 1
                    else:
                        break
                
                # Span 생성
                if span_sentences:
                    span_text = ' '.join([s[0] for s in span_sentences])
                    start_char = span_sentences[0][1]
                    end_char = span_sentences[-1][2]
                    
                    span = Span(
                        span_id=f"span_{span_id_counter}",
                        span_text=span_text,
                        start_char=start_char,
                        end_char=end_char,
                        question_block_index=block_idx,
                        sentences=span_sentences
                    )
                    spans.append(span)
                    span_id_counter += 1
        
        return spans
    
    @staticmethod
    def _is_problem_action_result_pattern(prev: str, current: str) -> bool:
        """
        문제-행동-결과 패턴 확인
        
        이전 문장과 현재 문장이 문제-행동-결과 패턴을 따르는지 확인합니다.
        
        Args:
            prev: 이전 문장 텍스트
            current: 현재 문장 텍스트
        
        Returns:
            패턴을 따르면 True, 아니면 False
        """
        prev_lower = prev.lower()
        current_lower = current.lower()
        
        # 문제 키워드
        problem_keywords = ['문제', '이슈', '과제', '도전', '어려움', '장애', '불편', '부족']
        # 행동 키워드
        action_keywords = ['개발', '구현', '설계', '작업', '수행', '해결', '개선', '처리']
        # 결과 키워드
        result_keywords = ['결과', '성과', '효과', '향상', '증가', '개선', '완료', '달성']
        
        prev_has_problem = any(kw in prev_lower for kw in problem_keywords)
        prev_has_action = any(kw in prev_lower for kw in action_keywords)
        current_has_action = any(kw in current_lower for kw in action_keywords)
        current_has_result = any(kw in current_lower for kw in result_keywords)
        
        return (prev_has_problem and current_has_action) or (prev_has_action and current_has_result)
    
    @staticmethod
    def _has_reference_pronoun(sentence: str) -> bool:
        """
        지시어/대명사 의존 확인
        
        문장이 이전 문장을 참조하는 지시어나 대명사를 포함하는지 확인합니다.
        맥락 보조가 필요한 키워드를 확인합니다.
        
        Args:
            sentence: 확인할 문장 텍스트
        
        Returns:
            지시어/대명사가 있으면 True, 없으면 False
        """
        # 맥락 보조 키워드 (a1/a2 규칙)
        # kh-vector-similarity의 CONTEXT_KEYWORDS 기반 확장
        context_keywords = [
            "그때", "이를 통해", "이러한", "이는", "이 경험을 통해",
            "이후", "그 결과", "이 과정에서", "이런", "이런 식으로",
            "이런 방식으로", "이런 경험을", "이런 과정을", "이런 문제를"
        ]
        
        # 키워드 직접 매칭 (더 빠름)
        if any(keyword in sentence for keyword in context_keywords):
            return True
        
        # 정규표현식 패턴 (기존 로직 유지)
        reference_patterns = [
            r'이\s+과정',
            r'이를\s+통해',
            r'그\s+결과',
            r'이로\s+인해',
            r'이에\s+따라',
            r'이러한',
            r'그러한',
            r'이런',
            r'그런'
        ]
        
        for pattern in reference_patterns:
            if re.search(pattern, sentence, re.IGNORECASE):
                return True
        
        return False
    
    @staticmethod
    def _is_link_or_material_sentence(sentence: str) -> bool:
        """
        링크/자료 제시 문장 확인
        
        문장이 링크나 자료를 제시하는 문장인지 확인합니다.
        
        Args:
            sentence: 확인할 문장 텍스트
        
        Returns:
            링크/자료 제시 문장이면 True, 아니면 False
        """
        link_patterns = [
            r'http[s]?://',
            r'www\.',
            r'링크',
            r'첨부',
            r'자료',
            r'파일'
        ]
        
        for pattern in link_patterns:
            if re.search(pattern, sentence, re.IGNORECASE):
                return True
        return False

