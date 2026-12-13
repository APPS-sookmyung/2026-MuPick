#!/usr/bin/env python3
"""works_tagged.json / evidence.json 을 읽어 분류 통계를 출력한다.

출력 항목
  1. 장르 기본값(드라마 fallback)으로 분류된 작품 수
  2. 특성(feature)이 비어 있는 작품 수
  3. 장르 분포
  4. 특성 분포
  5. 작품당 장르 개수 분포
  6. 작품당 특성 개수 분포
  7. 작품당 장르+특성 개수 분포

사용법
  python tag_check.py
  python tag_check.py --tagged data/works_tagged.json --evidence data/evidence.json
"""
import argparse
import json
import sys
from collections import Counter


def load(path, required=True):
    try:
        with open(path, encoding="utf-8") as fp:
            return json.load(fp)
    except FileNotFoundError:
        if required:
            sys.exit(f"파일을 찾을 수 없음: {path}")
        return None


def bar(c, total, width=30):
    return "█" * round(width * c / total) if total else ""


def print_counter(title, counter, total, order=None, key_fmt=str):
    print(f"\n[{title}]")
    keys = order if order is not None else sorted(counter)
    w = max((len(key_fmt(k)) for k in keys), default=4)
    for k in keys:
        c = counter.get(k, 0)
        print(f"  {key_fmt(k):<{w}}  {c:>4}편  {c / total:>5.1%}  {bar(c, total)}")


def print_count_dist(title, values, total):
    """values: 작품별 개수 리스트 → 개수별 작품 수 (0 ~ max 빈 칸 포함)"""
    c = Counter(values)
    print_counter(title, c, total, order=list(range(0, max(values) + 1)), key_fmt=lambda k: f"{k}개")
    print(f"  평균 {sum(values) / total:.2f}개 · 최대 {max(values)}개")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tagged", default="data/works_tagged.json")
    ap.add_argument("--evidence", default="data/evidence.json")
    a = ap.parse_args()

    works = load(a.tagged)
    evid = load(a.evidence, required=False)
    n = len(works)
    print(f"전체 {n}편")

    # 1. 장르 기본값 적용 / 2. 특성 비어 있음
    print("\n[기본값·빈값]")
    if evid is not None:
        fb = sum(1 for e in evid if e.get("fallback"))
        print(f"  장르 기본값(드라마 fallback) 적용  {fb:>4}편  {fb / n:>5.1%}")
    else:
        print(f"  장르 기본값 적용: evidence.json 없음 → 집계 불가 ({a.evidence})")
    no_feat = sum(1 for w in works if not w.get("feature"))
    print(f"  특성 비어 있음                    {no_feat:>4}편  {no_feat / n:>5.1%}")

    # 3, 4. 분포 (많은 순)
    gc = Counter(x for w in works for x in w.get("genre", []))
    fc = Counter(x for w in works for x in w.get("feature", []))
    print_counter("장르 분포 (복수 부여라 합계가 전체보다 클 수 있음)", gc, n, order=[k for k, _ in gc.most_common()])
    print_counter("특성 분포 (복수 부여)", fc, n, order=[k for k, _ in fc.most_common()])

    # 5, 6, 7. 작품당 개수 분포
    g_cnt = [len(w.get("genre", [])) for w in works]
    f_cnt = [len(w.get("feature", [])) for w in works]
    print_count_dist("작품당 장르 개수 분포", g_cnt, n)
    print_count_dist("작품당 특성 개수 분포", f_cnt, n)
    print_count_dist("작품당 장르+특성 개수 분포", [g + f for g, f in zip(g_cnt, f_cnt)], n)


if __name__ == "__main__":
    main()