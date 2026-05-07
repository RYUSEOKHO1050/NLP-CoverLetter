"""
문장 분할 모듈

텍스트를 문장 단위로 분할
kss 라이브러리 우선 사용, 실패 시 regex fallback
"""
import re
from typing import List, Tuple, Optional

# kss 라이브러리 import (없으면 None)
try:
    import kss
    HAS_KSS = True
except ImportError:
    HAS_KSS = False

from app.services.pipeline.models import QuestionBlock


class SentenceSplitter:
    """
    문장 분할 클래스
    
    텍스트를 문장 단위로 분할하고 위치 정보를 추적합니다.
    kss 라이브러리를 우선 사용하고, 실패 시 정규표현식 fallback을 사용합니다.
    """
    
    @staticmethod
    def split_sentences(
        question_blocks: List[QuestionBlock]
    ) -> List[Tuple[QuestionBlock, List[Tuple[str, int, int]]]]:
        """
        문항 답변 내부 문장 분할
        
        Args:
            question_blocks: 문항 블록 리스트
        
        Returns:
            (QuestionBlock, sentences) 튜플 리스트
        """
        result = []
        
        for block in question_blocks:
            sentences = SentenceSplitter.split_into_sentences(
                block.answer_text,
                block.answer_start_char
            )
            result.append((block, sentences))
        
        return result
    
    @staticmethod
    def split_into_sentences(
        text: str,
        base_offset: int
    ) -> List[Tuple[str, int, int]]:
        """
        텍스트를 문장 단위로 분할
        
        kss 라이브러리를 우선 사용하고, 실패 시 정규표현식 fallback을 사용합니다.
        원문의 문자 시퀀스 보존이 최우선입니다.
        
        Args:
            text: 입력 텍스트
            base_offset: 텍스트의 시작 char 위치
        
        Returns:
            (sentence_text, start_char, end_char) 튜플 리스트
        """
        if not text or not text.strip():
            return []
        
        # kss 우선 시도
        if HAS_KSS:
            sentences = SentenceSplitter.split_with_kss(text)
            if sentences is not None:
                # base_offset 적용
                return [(sent, base_offset + start, base_offset + end) 
                        for sent, start, end in sentences]
        
        # regex fallback
        return SentenceSplitter.split_with_regex(text, base_offset)
    
    @staticmethod
    def split_with_kss(text: str) -> Optional[List[Tuple[str, int, int]]]:
        """
        kss 라이브러리를 사용한 문장 분할
        
        Args:
            text: 입력 텍스트
        
        Returns:
            (sentence_text, start_char, end_char) 튜플 리스트 또는 None (실패 시)
        """
        try:
            sentences = kss.split_sentences(text)
            result = []
            cursor = 0
            
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                
                # 원본 텍스트에서 정확한 위치 찾기 (cursor 기반으로 중복 매칭 방지)
                offset = text.find(sent, cursor)
                if offset == -1:
                    # 찾지 못하면 cursor 위치 사용
                    start = cursor
                    end = cursor + len(sent)
                else:
                    start = offset
                    end = offset + len(sent)
                
                result.append((sent, start, end))
                cursor = end
            
            return result if result else None
        except Exception:
            # kss 분할 실패 시 None 반환하여 fallback으로 넘어감
            return None
    
    @staticmethod
    def split_with_regex(
        text: str,
        base_offset: int
    ) -> List[Tuple[str, int, int]]:
        """
        정규표현식 기반 문장 분할 (fallback)
        
        Args:
            text: 입력 텍스트
            base_offset: 텍스트의 시작 char 위치
        
        Returns:
            (sentence_text, start_char, end_char) 튜플 리스트
        """
        sentences = []
        
        # 한글 문장 종결 패턴: 마침표, 물음표, 느낌표
        # 소수점(숫자.숫자)을 제외하기 위해 더 정교한 패턴 사용
        # 패턴: 문장 종결 기호 앞에 숫자가 오지 않도록 수정
        pattern = r'([^.!?。\n]+(?<!\d\.\d)(?<!\d)[.!?。\n]+|[^.!?。\n]+$)'
        matches = list(re.finditer(pattern, text))
        
        i = 0
        while i < len(matches):
            match = matches[i]
            sentence = match.group(0).strip()
            
            # 숫자.숫자 패턴이 포함된 짧은 문장인 경우 다음 매치와 합치기
            if re.search(r'\d+\.\d+', sentence) and len(sentence) < 30 and i + 1 < len(matches):
                next_match = matches[i + 1]
                next_sentence = next_match.group(0).strip()
                # 다음 문장과 합치기
                combined = text[match.start():next_match.end()].strip()
                if len(combined) >= 5:
                    start_char = base_offset + match.start()
                    end_char = base_offset + next_match.end()
                    sentences.append((combined, start_char, end_char))
                    i += 2
                    continue
            
            if sentence and len(sentence) >= 5:  # 너무 짧은 문장 제외
                start_char = base_offset + match.start()
                end_char = base_offset + match.end()
                sentences.append((sentence, start_char, end_char))
            i += 1
        
        return sentences

