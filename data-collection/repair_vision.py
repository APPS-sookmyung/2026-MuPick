"""
vision_result.jsonl 에 저장된 '파싱 실패(parse_ok=false)' 행을 API 재호출 없이 복구한다.

원인: 응답이 max_tokens 에서 잘리면 JSON 이 닫히지 않아 파싱에 실패하고 plot 이 비어 저장된다.
      하지만 raw 에는 줄거리가 온전히 들어있는 경우가 대부분이라 거기서 다시 꺼낸다.

사용법
  python repair_vision.py                          # data/vision_result.jsonl 복구
  python repair_vision.py data/vision_haiku.jsonl  # 다른 파일 복구

동작
  1) 구버전 키 synopsis -> plot 으로 통일
  2) parse_ok=false 이면서 raw 에서 줄거리가 온전히 나오는 행: plot/intro 를 채우고 recovered=true 로 표시
  3) raw 에서도 줄거리가 불완전한 행: 파일에서 제거 -> kopis_vision_v2.py 를 다시 실행하면 그 건만 재처리
"""
import json
import sys
from pathlib import Path

from kopis_vision import salvage_field  # 같은 폴더에 kopis_vision.py 가 있어야 한다


def main(path: Path):
    if not path.exists():
        raise SystemExit(f"{path} 파일이 없습니다.")

    rows = []
    for l in path.open(encoding="utf-8"):
        if l.strip():
            try:
                rows.append(json.loads(l))
            except json.JSONDecodeError:
                print(f"[warn] 손상된 줄 무시: {l[:40]!r}")

    kept, fixed, dropped = [], [], []
    for r in rows:
        if "synopsis" in r:  # 구버전 키 통일
            r["plot"] = r.pop("synopsis")

        if r.get("parse_ok", True) or r.get("plot"):
            kept.append(r)  # 정상 행은 그대로
            continue

        raw = r.get("raw", "")
        plot, plot_ok = salvage_field(raw, "synopsis")
        if plot_ok:
            intro, _ = salvage_field(raw, "intro")
            r["plot"], r["intro"], r["recovered"] = plot, intro, True
            kept.append(r)
            fixed.append(r)
        else:
            dropped.append(r)  # 줄거리 자체가 불완전 -> 재처리 대상

    with path.open("w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"전체 {len(rows)}건 | 정상 {len(kept) - len(fixed)} | 복구 {len(fixed)} | 제거(재처리 필요) {len(dropped)}")
    for r in fixed:
        tail = " (intro 는 잘린 상태)" if r.get("truncated") else ""
        print(f"  복구 {r['work_id']} {r['name']}: plot {len(r['plot'])}자{tail}")
    for r in dropped:
        print(f"  제거 {r['work_id']} {r['name']}: 줄거리 불완전 -> 다시 실행하면 재처리됩니다")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/vision_result.jsonl"))