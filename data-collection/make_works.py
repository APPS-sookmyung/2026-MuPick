import re
import copy
import json
import unicodedata

# 설정
INPUT_FILE = "data/performances.json"                              # collect.py의 결과 (수정하지 않음)
OUTPUT_PERFORMANCES_FILE = "data/performances_with_work_id.json"   # work_id가 추가된 공연별 데이터
OUTPUT_WORKS_FILE = "data/works.json"                              # 작품별 데이터 (work_id당 1개)

# 수동 작품 그룹 지정 (대표 작품명: 같은 작품으로 묶을 공연명들)
MANUAL_WORK_GROUPS = {
    "미드나잇: 액터뮤지션": [
        "미드나잇: 액터뮤지션",
        "미드나잇: 액터뮤지션 THE CHOICE",
        "미드나잇: 액터뮤지션 THE FINAL"
    ],
    "더 라스트맨": [
        "더 라스트맨",
        "더 라스트맨 2차"
    ],
    "빨래": [
        "빨래",
        "빨래: 31차 프로덕션",
        "빨래: 32차 프로덕션"
    ],
    "사의찬미": [
        "사의찬미",
        "사의찬미 2ND STAGE"
    ]
}


# 3단계: 작품 ID(work_id) 부여
def normalize_name(name):
    name = unicodedata.normalize("NFKC", name)
    # 제목 뒤의 지역명 제거
    name = re.sub(r"\s*\[[^\]]+\]\s*$", "", name)
    # 앞뒤 공백 제거
    name = name.strip()
    # 연속된 공백 하나로 통일
    name = re.sub(r"\s+", " ", name)
    # 문장부호 앞뒤 공백 제거
    name = re.sub(r"\s*([,，:：])\s*", r"\1", name)
    return name


def assign_work_ids(performances):
    # 수동 매핑 정규화
    manual_name_map = {}
    for representative, names in MANUAL_WORK_GROUPS.items():
        representative = normalize_name(representative)
        for name in names:
            normalized = normalize_name(name)

            # 하나의 작품명은 하나의 그룹에만 속하도록 확인
            if normalized in manual_name_map:
                raise ValueError(f"중복 수동 매핑 발견: {normalized}")

            manual_name_map[normalized] = representative

    def representative_of(item):
        normalized_name = normalize_name(item["name"])
        return manual_name_map.get(normalized_name, normalized_name)

    # 작품명 정렬 후 ID 부여
    work_names = {representative_of(item) for item in performances if item.get("name")}
    work_id_map = {
        name: f"W{i:04d}"
        for i, name in enumerate(sorted(work_names), start=1)
    }

    # 각 공연에 work_id 추가
    for item in performances:
        if not item.get("name"):
            continue
        item["work_id"] = work_id_map[representative_of(item)]

    print(f"전체 공연 수: {len(performances)}")
    print(f"고유 작품 수: {len(work_id_map)}")

    print("\n[수동 매핑 적용 결과]")
    for representative, names in MANUAL_WORK_GROUPS.items():
        normalized_representative = normalize_name(representative)

        # 실제 데이터에 존재하는 작품인지 확인
        if normalized_representative not in work_id_map:
            print(f"\n{representative}: 매칭된 공연 없음")
            continue

        work_id = work_id_map[normalized_representative]
        print(f"\n{representative}")
        for name in names:
            print(f"  - {name} → {work_id}")

    return performances


# 4단계: 작품별 데이터(works) 생성
def make_works(performances):
    seen_work_ids = set()
    works = []

    for performance in performances:
        work_id = performance.get("work_id")

        # work_id가 이미 저장되어 있다면 건너뛰기
        if work_id in seen_work_ids:
            continue
        seen_work_ids.add(work_id)

        # performances 원본이 바뀌지 않도록 복사본 사용
        work = copy.deepcopy(performance)

        # 공연명 맨 뒤의 [지역명] 제거
        work["name"] = re.sub(r"\s*\[[^\]]*\]\s*$", "", work["name"]).strip()
        works.append(work)

    print(f"\n기존 공연 수: {len(performances)}")
    print(f"중복 제거 후 작품 수: {len(works)}")
    print(f"제거된 공연 수: {len(performances) - len(works)}")
    return works


# 실행
if __name__ == "__main__":
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        performances = json.load(f)

    performances = assign_work_ids(performances)
    works = make_works(performances)

    with open(OUTPUT_PERFORMANCES_FILE, "w", encoding="utf-8") as f:
        json.dump(performances, f, ensure_ascii=False, indent=4)
    with open(OUTPUT_WORKS_FILE, "w", encoding="utf-8") as f:
        json.dump(works, f, ensure_ascii=False, indent=4)

    print(f"\n저장 완료: {OUTPUT_PERFORMANCES_FILE} ({len(performances)}개), {OUTPUT_WORKS_FILE} ({len(works)}개)")