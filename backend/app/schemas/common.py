from pydantic import BaseModel, Field
from typing import Generic, TypeVar, Optional

T = TypeVar('T')


class SuccessResponse(BaseModel, Generic[T]):
    """성공 응답 포맷"""
    success: bool = Field(
        True,
        description="요청 성공 여부",
        example=True
    )
    data: T = Field(
        ...,
        description="응답 데이터"
    )


class ErrorResponse(BaseModel):
    """에러 응답 포맷"""
    success: bool = Field(
        False,
        description="요청 성공 여부",
        example=False
    )
    error: dict = Field(
        ...,
        description="에러 정보",
        example={
            "code": "INVALID_TEXT",
            "message": "텍스트가 유효하지 않습니다."
        }
    )

    @classmethod
    def create(cls, code: str, message: str):
        return cls(
            success=False,
            error={
                "code": code,
                "message": message
            }
        )

