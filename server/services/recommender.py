"""콘텐츠 기반 추천 (1단계): 장르 · 특성 · 극장 규모 · 프로덕션.

- 장르/특성: IDF 가중 multi-hot 벡터의 코사인 유사도 (희귀한 태그가 일치할수록 더 높은 점수)
- 극장 규모: 순서형(소극장 < 중극장 < 대극장) 유사도  1 - |차이| / 2
- 프로덕션: 같으면 1, 다르면 0
- 장르 기본값(드라마 fallback, genre_fallback=True)은 '정보 없음'으로 보고 장르 벡터에서 제외
- 최종 점수 = 블록별 유사도의 가중합 (기본 가중치는 DEFAULT_WEIGHTS)

2단계(줄거리 임베딩)는 `embedding` 블록을 추가해 같은 가중합에 항을 더하는 식으로 확장한다.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np

VOLUME_ORDER = {"소극장": 0, "중극장": 1, "대극장": 2}
DEFAULT_WEIGHTS = {"genre": 0.45, "feature": 0.25, "volume": 0.15, "production": 0.15}

# 찜 목록 추천: 점수 = MAX_WEIGHT × (찜 중 가장 비슷한 작품과의 유사도) + (1 - MAX_WEIGHT) × (찜 전체 평균 유사도)
# 1.0 이면 최댓값만, 0.0 이면 평균만 사용
WISHLIST_MAX_WEIGHT = 0.5

def effective_genres(work: dict) -> List[str]:
    """기본값으로 붙은 장르(드라마 fallback)는 정보가 없는 것으로 취급."""
    if work.get("genre_fallback"):
        return []
    return list(work.get("genre") or [])


def _parse_date(s: Optional[str]) -> Optional[date]:
    try:
        y, m, d = (int(x) for x in (s or "").split("."))
        return date(y, m, d)
    except (ValueError, AttributeError):
        return None


class ContentRecommender:
    def __init__(self, works: Sequence[dict], weights: Optional[Dict[str, float]] = None):
        self.works = list(works)
        self.n = len(self.works)
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        # id(PF…) 와 work_id(W…) 어느 쪽으로든 작품을 찾을 수 있게 둘 다 등록
        self.id_index = {}
        for i, w in enumerate(self.works):
            self.id_index.setdefault(w["id"], i)
            if w.get("work_id"):
                self.id_index.setdefault(w["work_id"], i)

        # 어휘 사전
        self.genres = sorted({g for w in self.works for g in effective_genres(w)})
        self.features = sorted({f for w in self.works for f in (w.get("feature") or [])})
        self.volumes = list(VOLUME_ORDER)
        self.productions = sorted({w.get("production") for w in self.works if w.get("production")})
        self._g_idx = {g: i for i, g in enumerate(self.genres)}
        self._f_idx = {f: i for i, f in enumerate(self.features)}

        # 태그 블록 (IDF 가중 + L2 정규화)
        self._g_idf = self._idf([effective_genres(w) for w in self.works], self._g_idx)
        self._f_idf = self._idf([w.get("feature") or [] for w in self.works], self._f_idx)
        self.G = np.vstack([self._vec(effective_genres(w), self._g_idx, self._g_idf) for w in self.works])
        self.F = np.vstack([self._vec(w.get("feature") or [], self._f_idx, self._f_idf) for w in self.works])

        # 메타 블록
        self.vol = np.array([VOLUME_ORDER.get(w.get("volume"), -1) for w in self.works])
        self.prod = np.array([w.get("production") or "" for w in self.works], dtype=object)
        self.end_dates = [_parse_date(w.get("end_date")) for w in self.works]

    # ── 생성 ────────────────────────────────────────────────
    @classmethod
    def from_json(cls, path, **kw) -> "ContentRecommender":
        with open(Path(path), encoding="utf-8") as fp:
            return cls(json.load(fp), **kw)

    # ── 벡터화 ──────────────────────────────────────────────
    def _idf(self, tag_lists: Iterable[List[str]], idx: Dict[str, int]) -> np.ndarray:
        df = np.zeros(len(idx))
        for tags in tag_lists:
            for t in set(tags):
                df[idx[t]] += 1
        return np.log((self.n + 1) / (df + 1)) + 1.0

    @staticmethod
    def _vec(tags: Iterable[str], idx: Dict[str, int], idf: np.ndarray) -> np.ndarray:
        v = np.zeros(len(idx))
        for t in set(tags):
            if t in idx:
                v[idx[t]] = idf[idx[t]]
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    # ── 점수 ────────────────────────────────────────────────
    def _idx(self, work_id: str) -> int:
        """id 또는 work_id 로 내부 인덱스 조회. 없으면 KeyError."""
        return self.id_index[work_id]

    def _sim_to(self, idxs: List[int]) -> np.ndarray:
        """모든 작품(N) × 기준 작품(k) 유사도 행렬. 블록별 유사도의 가중합."""
        w = self.weights
        S = w["genre"] * (self.G @ self.G[idxs].T) + w["feature"] * (self.F @ self.F[idxs].T)
        qv = self.vol[idxs]
        known = (self.vol[:, None] >= 0) & (qv[None, :] >= 0)
        S += w["volume"] * np.where(known, 1.0 - np.abs(self.vol[:, None] - qv[None, :]) / 2.0, 0.0)
        qp = self.prod[idxs]
        S += w["production"] * ((self.prod[:, None] == qp[None, :]) & (self.prod[:, None] != ""))
        return S

    def _vol_sim(self, qvol: int) -> np.ndarray:
        return np.where(self.vol >= 0, 1.0 - np.abs(self.vol - qvol) / 2.0, 0.0)

    def _mask(self, *, active_only, volume, production, genres, today) -> np.ndarray:
        ok = np.ones(self.n, dtype=bool)
        if active_only:
            t = today or date.today()
            ok &= np.array([(d is None) or d >= t for d in self.end_dates])
        if volume:
            ok &= self.vol == VOLUME_ORDER[volume]
        if production:
            ok &= self.prod == production
        if genres:
            gi = [self._g_idx[g] for g in genres]
            ok &= (self.G[:, gi] > 0).any(axis=1)
        return ok

    def _top(self, scores: np.ndarray, ok: np.ndarray, limit: int, exclude: Optional[int] = None) -> List[int]:
        s = np.where(ok, scores, -np.inf)
        if exclude is not None:
            s[exclude] = -np.inf
        order = np.argsort(-s, kind="stable")[:limit]  # 동점은 데이터 순서 유지
        return [int(i) for i in order if np.isfinite(s[i])]

    # ── 공개 API ────────────────────────────────────────────
    def similar(
        self, work_id: str, limit: int = 10, *, active_only: bool = False,
        volume: Optional[str] = None, production: Optional[str] = None,
        genres: Optional[List[str]] = None, today: Optional[date] = None,
    ) -> dict:
        """특정 작품과 비슷한 작품. 없는 id 면 KeyError."""
        i = self._idx(work_id)
        scores = self._sim_to([i])[:, 0]
        self._check(volume=volume, production=production, genres=genres)
        ok = self._mask(active_only=active_only, volume=volume, production=production, genres=genres, today=today)
        q = self.works[i]
        q_genres, q_feats = set(effective_genres(q)), set(q.get("feature") or [])
        return {
            "query": {"id": q["id"], "work_id": q.get("work_id"), "name": q["name"], "genre": effective_genres(q), "feature": sorted(q_feats)},
            "query_has_tags": bool(q_genres or q_feats),  # False 면 규모/프로덕션만으로 추천 → 신뢰도 낮음
            "items": [self._item(j, scores[j], q_genres, q_feats, q.get("volume"), q.get("production"))
                      for j in self._top(scores, ok, limit, exclude=i)],
        }

    def recommend_for_wishlist(
        self, work_ids: Sequence[str], limit: int = 10, *, active_only: bool = False,
        volume: Optional[str] = None, production: Optional[str] = None,
        genres: Optional[List[str]] = None, because: int = 2, max_weight: Optional[float] = None,
        today: Optional[date] = None,
    ) -> dict:
        """찜한 모든 작품을 기준으로 추천.

        점수 = 후보 작품과 '찜한 각 작품' 사이 유사도(similar() 와 같은 공식)의 평균.
        찜한 작품 자체는 결과에서 제외한다. 데이터에 없는 id 는 무시하고 ignored_ids 로 알려 준다.
        각 추천에는 가장 비슷했던 찜 작품(because)을 붙여 '왜 추천됐는지' 보여 준다.
        """
        liked, ignored = [], []
        for wid in work_ids:
            try:
                i = self._idx(wid)
            except KeyError:
                ignored.append(wid)
                continue
            if i not in liked:  # 같은 작품을 id/work_id 로 중복 전달해도 한 번만 반영
                liked.append(i)
        if not liked:
            raise ValueError("찜한 작품 중 데이터에 있는 작품이 없습니다.")
        self._check(volume=volume, production=production, genres=genres)

        S = self._sim_to(liked)            # (N, k)
        mw = WISHLIST_MAX_WEIGHT if max_weight is None else max_weight
        scores = mw * S.max(axis=1) + (1.0 - mw) * S.mean(axis=1)
        ok = self._mask(active_only=active_only, volume=volume, production=production, genres=genres, today=today)
        ok[liked] = False

        lw = [self.works[i] for i in liked]
        taste_genres = {g for w in lw for g in effective_genres(w)}
        taste_feats = {f for w in lw for f in (w.get("feature") or [])}
        taste_vols = {w.get("volume") for w in lw if w.get("volume")}
        taste_prods = {w.get("production") for w in lw if w.get("production")}

        items = []
        for j in self._top(scores, ok, limit):
            item = self._item(j, scores[j], taste_genres, taste_feats, taste_vols, taste_prods)
            top = np.argsort(-S[j], kind="stable")[:because]
            item["because"] = [
                {"id": self.works[liked[t]]["id"], "work_id": self.works[liked[t]].get("work_id"),
                 "name": self.works[liked[t]]["name"], "similarity": round(float(S[j, t]), 4)}
                for t in top
            ]
            items.append(item)
        return {
            "liked": [{"id": w["id"], "work_id": w.get("work_id"), "name": w["name"]} for w in lw],
            "ignored_ids": ignored,
            "liked_has_tags": bool(taste_genres or taste_feats),  # False 면 규모/프로덕션만으로 추천 → 신뢰도 낮음
            "items": items,
        }

    def recommend_for_profile(
        self, genres: Optional[List[str]] = None, features: Optional[List[str]] = None,
        volume: Optional[str] = None, production: Optional[str] = None, limit: int = 10, *,
        active_only: bool = False, today: Optional[date] = None,
    ) -> dict:
        """사용자가 고른 취향(콜드스타트)으로 추천. 입력한 항목만으로 가중치를 재정규화."""
        genres, features = genres or [], features or []
        self._check(genres=genres, features=features, volume=volume, production=production)
        w = {k: v for k, v in self.weights.items()
             if (k == "genre" and genres) or (k == "feature" and features)
             or (k == "volume" and volume) or (k == "production" and production)}
        if not w:
            raise ValueError("장르/특성/규모/프로덕션 중 하나 이상을 입력하세요.")
        total = sum(w.values())
        scores = np.zeros(self.n)
        if genres:
            scores += w["genre"] / total * (self.G @ self._vec(genres, self._g_idx, self._g_idf))
        if features:
            scores += w["feature"] / total * (self.F @ self._vec(features, self._f_idx, self._f_idf))
        if volume:
            scores += w["volume"] / total * self._vol_sim(VOLUME_ORDER[volume])
        if production:
            scores += w["production"] / total * (self.prod == production)
        ok = self._mask(active_only=active_only, volume=None, production=None, genres=None, today=today)
        return {
            "profile": {"genres": genres, "features": features, "volume": volume, "production": production},
            "items": [self._item(j, scores[j], set(genres), set(features), volume, production)
                      for j in self._top(scores, ok, limit)],
        }

    # ── 보조 ────────────────────────────────────────────────
    def _check(self, genres=None, features=None, volume=None, production=None):
        bad = []
        bad += [f"genre:{g}" for g in (genres or []) if g not in self._g_idx]
        bad += [f"feature:{f}" for f in (features or []) if f not in self._f_idx]
        if volume and volume not in VOLUME_ORDER:
            bad.append(f"volume:{volume}")
        if production and production not in self.productions:
            bad.append(f"production:{production}")
        if bad:
            raise ValueError("알 수 없는 값: " + ", ".join(bad))

    @staticmethod
    def _match(value, query) -> bool:
        """query 가 단일 값이면 같은지, 집합이면 포함되는지."""
        if not query or not value:
            return False
        return value in query if isinstance(query, (set, list, tuple)) else value == query

    def _item(self, j: int, score: float, q_genres, q_feats, q_vol, q_prod) -> dict:
        w = self.works[j]
        g, f = set(effective_genres(w)), set(w.get("feature") or [])
        return {
            "id": w["id"], "work_id": w.get("work_id"), "name": w["name"], "poster": w.get("poster"),
            "volume": w.get("volume"), "production": w.get("production"),
            "start_date": w.get("start_date"), "end_date": w.get("end_date"),
            "genre": effective_genres(w), "feature": sorted(f),
            "score": round(float(score), 4),
            "reasons": {
                "shared_genres": sorted(g & set(q_genres)),
                "shared_features": sorted(f & set(q_feats)),
                "same_volume": self._match(w.get("volume"), q_vol),
                "same_production": self._match(w.get("production"), q_prod),
            },
        }