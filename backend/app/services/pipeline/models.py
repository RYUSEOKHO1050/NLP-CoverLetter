"""
파이프라인 데이터 모델 모듈
"""
from typing import List, Tuple
from dataclasses import dataclass


@dataclass
class QuestionBlock:
    """문항 블록"""
    question_text: str
    answer_text: str
    question_start_char: int
    question_end_char: int
    answer_start_char: int
    answer_end_char: int


@dataclass
class Span:
    """Span 정보"""
    span_id: str
    span_text: str
    start_char: int
    end_char: int
    question_block_index: int  # 소속 문항 인덱스
    sentences: List[Tuple[str, int, int]]  # (sentence_text, start_char, end_char)


@dataclass
class SourceQuestionProb:
    """SourceQuestion 확률 분포"""
    Q1: float
    Q2: float
    Q3: float

