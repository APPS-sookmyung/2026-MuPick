"""server/ 에서 실행:  pytest tests -q   (data/works_tagged.json 필요)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import recommend

app = FastAPI()
app.include_router(recommend.router)
client = TestClient(app)


def _any_id():
    return recommend.get_recommender().works[0]["id"]


def test_meta():
    r = client.get("/recommend/meta").json()
    assert r["genres"] and r["volumes"] == ["소극장", "중극장", "대극장"]


def test_similar_excludes_self_and_sorted():
    wid = _any_id()
    r = client.get(f"/recommend/work/{wid}", params={"limit": 5}).json()
    scores = [x["score"] for x in r["items"]]
    assert len(scores) == 5 and wid not in [x["id"] for x in r["items"]]
    assert scores == sorted(scores, reverse=True)


def test_filters():
    wid = _any_id()
    r = client.get(f"/recommend/work/{wid}", params={"volume": "대극장", "production": "라이선스"}).json()
    assert all(x["volume"] == "대극장" and x["production"] == "라이선스" for x in r["items"])


def test_errors():
    assert client.get("/recommend/work/NOPE").status_code == 404
    assert client.get(f"/recommend/work/{_any_id()}", params={"volume": "초대형"}).status_code == 422
    assert client.post("/recommend/profile", json={}).status_code == 422


def test_profile():
    r = client.post("/recommend/profile", json={"genres": ["스릴러"], "volume": "소극장", "limit": 5}).json()
    assert r["items"] and "스릴러" in r["items"][0]["genre"]

def test_wishlist():
    ws = recommend.get_recommender().works
    ids = [ws[0]["id"], ws[1]["work_id"], ws[0]["work_id"], "NOPE"]  # id/work_id 혼용 + 중복 + 없는 id
    r = client.post("/recommend/wishlist", json={"work_ids": ids, "limit": 5}).json()
    assert len(r["liked"]) == 2 and r["ignored_ids"] == ["NOPE"]
    got = [x["id"] for x in r["items"]]
    assert len(got) == 5 and not set(got) & {x["id"] for x in r["liked"]}  # 찜한 작품은 제외
    scores = [x["score"] for x in r["items"]]
    assert scores == sorted(scores, reverse=True)
    assert all(x["because"] for x in r["items"])


def test_wishlist_errors():
    assert client.post("/recommend/wishlist", json={"work_ids": ["NOPE"]}).status_code == 422
    assert client.post("/recommend/wishlist", json={"work_ids": []}).status_code == 422


def test_work_id_lookup():
    w = recommend.get_recommender().works[0]
    assert client.get(f"/recommend/work/{w['work_id']}").status_code == 200