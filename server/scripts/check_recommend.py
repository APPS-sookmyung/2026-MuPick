"""추천 결과를 콘솔로 확인. server/ 에서 실행.

  python scripts/check_recommend.py --find 시카고 미드나잇     # 작품명으로 id / work_id 찾기
  python scripts/check_recommend.py W0035 W0012 PF12345        # 여러 작품을 '찜 목록'으로 보고 추천
  python scripts/check_recommend.py W0035 --each               # 작품 하나씩 따로 비슷한 작품 보기
  옵션: --limit 5 / --active-only / --data data/works_tagged.json
id 는 id(PF…) 와 work_id(W…) 어느 쪽이든 됩니다."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.recommender import ContentRecommender  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("ids", nargs="*", help="작품 id (PF…) 또는 work_id (W…)")
ap.add_argument("--find", nargs="+", help="작품명에 포함된 문자열로 id 찾기")
ap.add_argument("--each", action="store_true", help="각 작품을 따로 추천 (기본: 전부 찜 목록으로 합쳐서)")
ap.add_argument("--limit", type=int, default=8)
ap.add_argument("--active-only", action="store_true")
ap.add_argument("--data", default=str(Path(__file__).resolve().parent.parent / "data" / "works_tagged.json"))
a = ap.parse_args()

rec = ContentRecommender.from_json(a.data)


def why(it):
    r = it["reasons"]
    return "+".join(filter(None, [
        ",".join(r["shared_genres"]), ",".join(r["shared_features"]),
        "같은규모" if r["same_volume"] else "", "같은프로덕션" if r["same_production"] else ""]))


def line(it):
    base = f"  {it['score']:.3f}  {it['name'][:24]:<26} {it['volume']}·{it['production']} {it['genre']} {it['feature']}  ← {why(it)}"
    if it.get("because"):
        base += "  | 비슷한 찜: " + ", ".join(f"{b['name'][:10]}({b['similarity']:.2f})" for b in it["because"])
    return base


if a.find:
    for q in a.find:
        hits = [w for w in rec.works if q.lower() in w["name"].lower()]
        print(f"'{q}': {len(hits)}건" if hits else f"'{q}' 없음")
        for w in hits:
            print(f"  {w['id']}  {w.get('work_id')}  {w['name']}  ({w['volume']}·{w['production']})")
    sys.exit()

if not a.ids:
    sys.exit("작품 id 를 입력하세요. (--find 작품명 으로 id 를 찾을 수 있습니다)")

if a.each:
    for wid in a.ids:
        try:
            r = rec.similar(wid, a.limit, active_only=a.active_only)
        except KeyError:
            print(f"{wid}: 없는 id")
            continue
        q = r["query"]
        note = "" if r["query_has_tags"] else "  ⚠ 태그 없음(규모/프로덕션만으로 추천)"
        print("=" * 70)
        print(f"{q['name']} ({q['id']}/{q['work_id']}) | 장르 {q['genre']} 특성 {q['feature']}{note}")
        for it in r["items"]:
            print(line(it))
else:
    r = rec.recommend_for_wishlist(a.ids, a.limit, active_only=a.active_only)
    print("=" * 70)
    print("찜 목록:", ", ".join(f"{x['name'][:12]}({x['work_id']})" for x in r["liked"]))
    if r["ignored_ids"]:
        print("⚠ 없는 id 무시:", r["ignored_ids"])
    if not r["liked_has_tags"]:
        print("⚠ 찜한 작품에 태그가 없어 규모/프로덕션만으로 추천")
    for it in r["items"]:
        print(line(it))