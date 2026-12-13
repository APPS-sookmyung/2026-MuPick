import os
import re
import json
import time
import random
import requests
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
from datetime import date, timedelta, datetime

# 수집할 날짜 기간
START_DATE = date(2026, 7, 1)
END_DATE = date(2026, 12, 31)

# 수집 대상에서 제외할 공연명 키워드
EXCLUDE_KEYWORDS = ["축제", "예술제", "목요예술무대", "콘서트", "쇼케이스", "갈라쇼", "Concert", "concert",
                    "페스티벌", "페스타", "Festival", "festival", "어워즈"]

# 파일 이름
PERFORMANCE_IDS_FILE = "data/performance_ids.json"      # 중간 저장: 공연 ID 목록
FACILITY_CACHE_FILE = "data/facility_cache.json"        # 중간 저장: 공연장 객석 정보 캐시
PROGRESS_FILE = "data/collection_progress.json"         # 중간 저장: 상세 수집 진행 상황
PERFORMANCES_FILE = "data/performances.json"            # 최종: 수집 완료된 공연별 데이터 (work_id 부여 전)

# 'data' 폴더가 없으면 자동으로 생성 (이미 있으면 에러 없이 넘어감)
os.makedirs("data", exist_ok=True)

# 요청 관련 설정 (차단 방지)
BASE_URL = "http://www.kopis.or.kr/openApi/restful"
LIST_URL = f"{BASE_URL}/pblprfr"
BATCH_SIZE = 15        # 이 횟수마다 휴식 (막히는 지점보다 작게 조정)
BATCH_REST = 180       # 배치 휴식 시간(초)
BLOCK_WAIT = 300       # 차단 시 첫 대기 시간(초)
MAX_WAIT = 1800        # 차단 시 최대 대기 시간(초)

start_time = time.time()

load_dotenv()
API_KEY = os.getenv("KOPIS_API_KEY")

if not API_KEY:
    raise ValueError("KOPIS_API_KEY를 찾을 수 없습니다.")

# 세션 재사용 + 브라우저 헤더
session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/xml,text/xml,*/*",
    "Accept-Language": "ko-KR,ko;q=0.9",
})

request_count = 0      # 누적 요청 횟수

# 공통 도우미
def load_json(path, default=None):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def kopis_get(url, params):
    """
    KOPIS GET 요청 헬퍼
    - 일정 횟수마다 휴식
    - 요청 간 랜덤 대기
    - 차단(Request Blocked)/5xx/타임아웃 시 풀릴 때까지 점점 길게 대기 후 재시도
    - 그 외 4xx 오류는 HTTPError로 예외 발생
    """
    global request_count

    # 배치 단위 휴식
    if request_count > 0 and request_count % BATCH_SIZE == 0:
        print(f"  [{request_count}회 요청] {BATCH_REST}초 휴식")
        time.sleep(BATCH_REST)

    wait = BLOCK_WAIT
    while True:
        try:
            res = session.get(url, params=params, timeout=15)
            blocked = res.status_code == 400 and "Request Blocked" in res.text

            if not blocked and res.status_code < 500:
                res.raise_for_status()
                request_count += 1
                time.sleep(random.uniform(3, 6))   # 요청 간 랜덤 대기
                return res

            reason = "Request Blocked" if blocked else f"HTTP {res.status_code}"

        except (requests.exceptions.Timeout,
                requests.exceptions.ConnectionError) as e:
            reason = type(e).__name__

        print(f"  [{reason}] {wait}초 후 재시도 (누적 요청 {request_count}회)")
        time.sleep(wait)
        wait = min(wait * 2, MAX_WAIT)


# ============================================================
# 1단계: 공연 ID 목록 수집
# ============================================================
def collect_performance_ids():
    performance_ids = load_json(PERFORMANCE_IDS_FILE)
    if performance_ids is not None:
        print(f"저장된 공연 목록 불러오기: {len(performance_ids)}개")
        return performance_ids

    performance_ids = []
    seen_ids = set()

    current_date = START_DATE
    while current_date <= END_DATE:
        # 최대 31일 단위로 조회
        period_end = min(current_date + timedelta(days=30), END_DATE)
        print(f"\n조회 기간: {current_date} ~ {period_end}")
        page = 1

        while True:
            params = {
                "service": API_KEY,
                "stdate": current_date.strftime("%Y%m%d"),
                "eddate": period_end.strftime("%Y%m%d"),
                "cpage": page,
                "rows": 100,
                "kidstate": "N",
                "shcate": "GGGA",
                "signgucode": "11"
            }

            response = kopis_get(LIST_URL, params)
            root = ET.fromstring(response.text)
            db_list = root.findall(".//db")

            # 조회 결과가 없으면 다음 날짜 구간으로
            if not db_list:
                break
            for db in db_list:
                performance_id = db.findtext("mt20id")
                # 중복 공연 제거
                if performance_id and performance_id not in seen_ids:
                    performance_ids.append(performance_id)
                    seen_ids.add(performance_id)
            print(f"  {page}페이지 수집 완료: {len(db_list)}개")

            # 마지막 페이지라면 종료
            if len(db_list) < 100:
                break
            page += 1

        # 다음 조회 구간으로 이동
        current_date = period_end + timedelta(days=1)

    save_json(PERFORMANCE_IDS_FILE, performance_ids)
    print(f"공연 목록 저장 완료: {len(performance_ids)}개")
    return performance_ids


# 2단계: 공연 상세 정보 수집
# 제작 유형 분류
def get_production(db):
    license_type = db.findtext("musicallicense")
    create_type = db.findtext("musicalcreate")
    if create_type == "Y" and license_type == "N":
        return "창작"
    elif license_type == "Y" and create_type == "N":
        return "라이선스"
    elif create_type == "Y" and license_type == "Y":
        return "확인 필요"
    else:
        return "미분류"


# 객석 수에 따른 극장 규모 분류
def get_volume(seat_count):
    if seat_count is None:
        return "정보 없음"
    if seat_count <= 400:
        return "소극장"
    elif seat_count <= 999:
        return "중극장"
    else:
        return "대극장"


# 공연 기간(일수) 계산 - 시작일과 종료일을 모두 포함
def get_duration_days(start_text, end_text):
    try:
        start = datetime.strptime(start_text.strip(), "%Y.%m.%d")
        end = datetime.strptime(end_text.strip(), "%Y.%m.%d")
    except (ValueError, AttributeError):
        return None   # 날짜를 읽지 못하면 판단 불가
    return (end - start).days + 1


# 공연장별 객석 정보 (캐싱: 파일로도 저장해서 재실행 시 요청 절약)
facility_cache = load_json(FACILITY_CACHE_FILE, {})
if facility_cache:
    print(f"저장된 공연장 캐시 불러오기: {len(facility_cache)}개")


def get_facility_info(facility_id):
    if not facility_id:
        return {}

    if facility_id in facility_cache:
        return facility_cache[facility_id]

    response = kopis_get(f"{BASE_URL}/prfplc/{facility_id}", {"service": API_KEY})

    root = ET.fromstring(response.text)
    db = root.find("db")

    hall_info = {}

    if db is not None:
        for node in db.iter():
            hall_id = node.findtext("mt13id")
            seat_text = node.findtext("seatscale")

            if hall_id and seat_text:
                digits = re.sub(r"[^\d]", "", seat_text)

                if digits:
                    hall_info[hall_id] = int(digits)

    facility_cache[facility_id] = hall_info
    save_json(FACILITY_CACHE_FILE, facility_cache)
    return hall_info


def print_request_error(e, label):
    print(f"\n{label}")
    print(f"오류 유형: {type(e).__name__}")
    if getattr(e, "response", None) is not None:
        print(f"상태 코드: {e.response.status_code}")
        print(f"응답 내용: {e.response.text[:1000]}")


def collect_performances(performance_ids):
    """
    상세 정보를 수집해 (performances, finished)를 반환.
    오류로 중단되면 finished=False이고, 다시 실행하면 이어서 수집한다.
    """
    # 기존 수집 진행 상황 불러오기
    progress = load_json(PROGRESS_FILE)
    if progress:
        performances = progress["performances"]
        processed_ids = set(progress["processed_ids"])
    else:
        performances = []
        processed_ids = set()

    def save_progress():
        save_json(PROGRESS_FILE, {
            "performances": performances,
            "processed_ids": list(processed_ids)
        })

    remaining = [pid for pid in performance_ids if pid not in processed_ids]
    print(f"이미 처리한 공연(이전 포함): {len(processed_ids)}개")
    print(f"이번 목록 중 겹치는 공연: {len(performance_ids) - len(remaining)}개")
    print(f"이번에 새로 처리할 공연: {len(remaining)}개")

    # 제외 사유별 카운트
    skip = {"child": 0, "title": 0, "production": 0, "period": 0, "seat": 0}
    finished = True

    def skip_and_record(performance_id, reason):
        processed_ids.add(performance_id)
        save_progress()
        skip[reason] += 1

    for performance_id in remaining:
        try:
            response = kopis_get(f"{BASE_URL}/pblprfr/{performance_id}", {"service": API_KEY})
        except requests.exceptions.RequestException as e:
            print_request_error(e, f"상세정보 요청 실패: {performance_id}")
            save_progress()
            finished = False
            break

        root = ET.fromstring(response.text)
        db = root.find("db")

        if db is None:
            processed_ids.add(performance_id)
            save_progress()
            continue

        # 아동 공연 제외
        if db.findtext("child") == "Y":
            skip_and_record(performance_id, "child")
            continue

        performance_name = (db.findtext("prfnm") or "").strip()

        # 공연명 키워드 제외
        if any(keyword in performance_name for keyword in EXCLUDE_KEYWORDS):
            skip_and_record(performance_id, "title")
            continue

        # 제작 유형 미분류 제외
        if get_production(db) == "미분류":
            skip_and_record(performance_id, "production")
            continue

        # 공연 기간 3일 이하 제외
        duration = get_duration_days(db.findtext("prfpdfrom"), db.findtext("prfpdto"))
        if duration is not None and duration <= 3:
            skip_and_record(performance_id, "period")
            continue

        facility_id = db.findtext("mt10id")
        hall_id = db.findtext("mt13id")

        try:
            hall_info = get_facility_info(facility_id)
        except requests.exceptions.RequestException as e:
            print_request_error(e, f"공연장 정보 요청 실패: {facility_id}")
            save_progress()
            finished = False
            break
        seat_count = hall_info.get(hall_id)

        # 공연장 정보가 없는 경우 제외
        if seat_count is None or seat_count <= 0:
            skip_and_record(performance_id, "seat")
            continue

        performances.append({
            "id": db.findtext("mt20id"),
            "name": db.findtext("prfnm"),
            "poster": db.findtext("poster"),
            "start_date": db.findtext("prfpdfrom"),
            "end_date": db.findtext("prfpdto"),
            "time": db.findtext("prfruntime"),
            "age": db.findtext("prfage"),
            "plot": (db.findtext("sty") or "").strip(),
            "volume": get_volume(seat_count),
            "production": get_production(db),
            "facility_id": facility_id,
            "hall_id": hall_id,
            "styurls": [
                url.text.strip()
                for url in db.findall("./styurls/styurl")
                if url.text and url.text.strip()
            ]
        })

        # 정상 수집한 ID도 처리 목록에 기록
        processed_ids.add(performance_id)
        save_progress()

    print(f"아동 공연 제외: {skip['child']}개")
    print(f"공연명 키워드 제외: {skip['title']}개")
    print(f"제작 유형 미분류 제외: {skip['production']}개")
    print(f"공연 기간 3일 이하 제외: {skip['period']}개")
    print(f"공연장 정보 제외: {skip['seat']}개")
    print(f"최종 수집된 공연 수: {len(performances)}개")

    if not finished:
        print(f"오류로 중단됨 (처리 {len(processed_ids)}/{len(performance_ids)}개). "
              "현재까지의 진행 상황은 저장했으니 다시 실행하면 이어서 수집합니다.")

    return performances, finished

# 실행
if __name__ == "__main__":
    performance_ids = collect_performance_ids()
    performances, finished = collect_performances(performance_ids)

    if finished:
        save_json(PERFORMANCES_FILE, performances)
        print(f"\n수집 데이터 저장 완료: {PERFORMANCES_FILE} ({len(performances)}개)")
        print("다음 단계: make_works.py 실행")
    else:
        print(f"\n수집이 끝나지 않아 {PERFORMANCES_FILE}은 저장하지 않았습니다. "
              "문제를 해결한 뒤 다시 실행하면 이어서 수집합니다.")

    elapsed_time = time.time() - start_time
    print(f"총 실행 시간: {elapsed_time / 60:.2f}분")