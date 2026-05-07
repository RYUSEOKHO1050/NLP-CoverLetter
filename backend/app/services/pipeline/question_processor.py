"""
문항 처리 모듈

문항 블록 생성 및 관리
"""
from typing import List, Tuple
from app.services.pipeline.models import QuestionBlock


class QuestionProcessor:
    """
    문항 처리 클래스
    
    지원서 텍스트를 문항 블록으로 분리하고 관리합니다.
    """
    
    @staticmethod
    def create_question_blocks_from_texts(
        texts: List[Tuple[str, str]]
    ) -> List[QuestionBlock]:
        """
        texts 리스트로부터 문항 블록 생성
        
        Args:
            texts: (source_question, raw_text) 튜플 리스트
        
        Returns:
            QuestionBlock 리스트
        """
        blocks = []
        char_pos = 0
        
        for source_question, raw_text in texts:
            # 문항 텍스트 생성
            question_text = f"{source_question}."
            answer_text = raw_text
            
            # char 위치 계산
            q_start = char_pos
            q_end = q_start + len(question_text)
            a_start = q_end + 2  # "\n\n" 고려
            a_end = a_start + len(answer_text)
            
            blocks.append(QuestionBlock(
                question_text=question_text,
                answer_text=answer_text,
                question_start_char=q_start,
                question_end_char=q_end,
                answer_start_char=a_start,
                answer_end_char=a_end
            ))
            
            # 다음 문항을 위한 위치 업데이트
            char_pos = a_end + 2  # "\n\n" 고려
        
        return blocks

