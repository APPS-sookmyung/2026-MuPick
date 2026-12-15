"""추천 API 라우터. main.py 에서 `app.include_router(recommend.router)` 로 등록."""
import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from schemas.recommend import ProfileRequest, WishlistRequest
from services.recommender import ContentRecommender

router = APIRouter(prefix="/recommend", tags=["recommend"])

DATA_PATH = Path(os.getenv("WORKS_PATH", Path(__file__).resolve().parent.parent / "data" / "works_tagged.json"))


@lru_cache(maxsize=1)
def get_recommender() -> ContentRecommender:
    return ContentRecommender.from_json(DATA_PATH)


@router.get("/meta")
def meta(rec: ContentRecommender = Depends(get_recommender)):
    """클라이언트의 취향 선택 UI 에 쓸 선택지 목록."""
    return {"genres": rec.genres, "features": rec.features,
            "volumes": rec.volumes, "productions": rec.productions}


@router.get("/work/{work_id}")
def similar_works(
    work_id: str,
    limit: int = Query(10, ge=1, le=50),
    active_only: bool = Query(False, description="공연 종료일이 지나지 않은 작품만"),
    volume: Optional[str] = None,
    production: Optional[str] = None,
    genre: Optional[List[str]] = Query(None, description="이 장르 중 하나라도 가진 작품만 (반복 지정 가능)"),
    rec: ContentRecommender = Depends(get_recommender),
):
    """이 작품과 비슷한 작품 추천. work_id 는 id(PF…) 또는 work_id(W…)."""
    try:
        return rec.similar(work_id, limit, active_only=active_only, volume=volume,
                           production=production, genres=genre)
    except KeyError:
        raise HTTPException(404, f"작품을 찾을 수 없음: {work_id}")
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/wishlist")
def by_wishlist(body: WishlistRequest, rec: ContentRecommender = Depends(get_recommender)):
    """찜한 모든 작품을 기준으로 추천. 찜한 작품은 결과에서 제외."""
    try:
        return rec.recommend_for_wishlist(body.work_ids, body.limit, active_only=body.active_only,
                                          volume=body.volume, production=body.production,
                                          genres=body.genres or None)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/profile")
def by_profile(body: ProfileRequest, rec: ContentRecommender = Depends(get_recommender)):
    """사용자가 고른 취향 기반 추천 (로그인/이력 없는 콜드스타트용)."""
    try:
        return rec.recommend_for_profile(body.genres, body.features, body.volume, body.production,
                                         body.limit, active_only=body.active_only)
    except ValueError as e:
        raise HTTPException(422, str(e))