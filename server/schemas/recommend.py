"""추천 API 요청 스키마."""
from typing import List, Optional

from pydantic import BaseModel, Field


class ProfileRequest(BaseModel):
    genres: List[str] = Field(default_factory=list, description="선호 장르")
    features: List[str] = Field(default_factory=list, description="선호 특성")
    volume: Optional[str] = Field(None, description="소극장 | 중극장 | 대극장")
    production: Optional[str] = Field(None, description="창작 | 라이선스")
    limit: int = Field(10, ge=1, le=50)
    active_only: bool = False


class WishlistRequest(BaseModel):
    work_ids: List[str] = Field(..., min_length=1, max_length=500,
                                description="찜한 작품 id 목록 (id 'PF…' 또는 work_id 'W…' 모두 가능)")
    limit: int = Field(10, ge=1, le=50)
    active_only: bool = Field(False, description="공연 종료일이 지나지 않은 작품만")
    volume: Optional[str] = Field(None, description="이 규모의 작품만 (필터)")
    production: Optional[str] = Field(None, description="이 프로덕션의 작품만 (필터)")
    genres: List[str] = Field(default_factory=list, description="이 장르 중 하나라도 가진 작품만 (필터)")