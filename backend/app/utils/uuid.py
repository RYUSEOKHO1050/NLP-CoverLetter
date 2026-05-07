"""
UUID 생성 유틸리티 모듈
"""
import uuid


def generate_uuid() -> str:
    """
    UUID 생성
    
    Returns:
        UUID 문자열
    """
    return str(uuid.uuid4())

