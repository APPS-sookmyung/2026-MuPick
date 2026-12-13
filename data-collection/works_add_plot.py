import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

WORKS_FILE = os.path.join(BASE_DIR, "data", "works.json")
VISION_FILE = os.path.join(BASE_DIR, "data", "vision_result.jsonl")

# 1. works.json 불러오기
with open(WORKS_FILE, "r", encoding="utf-8") as f:
    works = json.load(f)

# 2. vision_result.jsonl 불러오기
vision_data = {}
with open(VISION_FILE, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip():
            continue

        item = json.loads(line)
        performance_id = item.get("id")

        if performance_id:
            vision_data[performance_id] = item

# 3. ID 기준 매칭 및 속성 추가
matched = 0
unmatched = []

for work in works:
    performance_id = work.get("id")

    if performance_id not in vision_data:
        unmatched.append(performance_id)
        continue

    vision = vision_data[performance_id]

    work["plot"] = vision.get("plot") or ""
    work["intro"] = vision.get("intro") or ""

    matched += 1

# 4. works.json 저장
with open(WORKS_FILE, "w", encoding="utf-8") as f:
    json.dump(works, f, ensure_ascii=False, indent=4)

# 5. 결과 출력
print("\n작업 완료!")
print(f"전체 작품 수: {len(works)}개")
print(f"매칭 성공: {matched}개")
print(f"매칭 실패: {len(unmatched)}개")

if unmatched:
    print("매칭 실패 ID:", unmatched)

print(f"저장 파일: {WORKS_FILE}")
