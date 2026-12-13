## 뮤지컬 추천 시스템을 위한 데이터 수집 및 가공
- KOPIS Open API와 Claude Vision API를 활용하여 데이터를 수집 및 정제하고, 줄거리 기반 장르 및 특성 태그를 생성하는 파이프라인입니다.

### venv 가상 환경 설정
```bash
pip install requests python-dotenv anthropic pillow tqdm
```

### 파일
```plain text
    ├── collect.py          # 1. KOPIS API 공연 목록 및 상세 정보 수집
    ├── make_works.py       # 2. 동일 작품 그룹핑(work_id 부여) 및 중복 제거
    ├── kopis_vision.py     # 3. 상세 이미지(styurls) 기반 줄거리/작품소개 추출
    ├── plot_check.py       # (보조) 추출 결과 누락 확인
    ├── repair_vision.py    # (보조) 파싱 실패(잘린 JSON) 복구
    ├── works_add_plot.py   # 4. works.json에 추출된 plot, intro 병합
    ├── tag.py              # 5. 줄거리/소개 기반 장르(genre) 및 특성(feature) 태깅
    └── data/
        ├── performance_ids.json
        ├── collection_progress.json
        ├── facility_cache.json
        ├── performances.json               # [1단계 최종]
        ├── performances_with_work_id.json
        ├── works.json                      # [2·4단계 최종]
        ├── vision_result.jsonl             # [3단계 최종]
        ├── works_tagged.json               # [5단계 최종] 최종 사용 데이터
        └── evidence.json
```

### 기본 데이터 수집
1. ```collect.py```
    - 공연 ID 목록 수집
        - ```performance_ids.json``` : 수집된 공연 목록
    - 수집된 공연 ID 기반 상세 정보 수집
        - ```collection_progress.json``` : API 호출 실패 대비 중간 저장
        - ```facility_cache.json``` : 공연장 id + 좌석수 캐싱
    - 최종 output
        - ```performances.json``` : 최종 수집된 공연 데이터

2. ```make_works.py```
    - 동일한 작품의 다른 시즌에 대해 같은 작품 ID부여
        - ```performances_with_work_id.json```
    - 작품별 중복 제거 및 공연명 뒤의 지역명 등 제거
        - ```works.json``` : work_id 기준 데이터셋

### plot 속성 빈문자열 처리
3. ```kopis_vision.py```
    - works.json의 서브 이미지 URL → Claude vision 모델로 추출
    - 최종 output
        - ```vision_result.jsonl``` : intro, plot 파싱 결과 저장

4. ```works_add_plot.py```
    - works.json에 vision_result.jsonl의 plot,intro 속성 추가

- 보조 파일
    - ```plot_check.py``` : vision_result.jsonl 에서 plot과 intro가 여전히 비어있는 공연 확인
    - ```repair_vision.py``` : vision_result.jsonl의 파싱 오류 보완

### 장르 및 특성 태깅
5. ```tag.py```
    - intro, plot 속성으로부터 수동 태깅
        - genre : 점수 임계값을 넘은 장르 상위 최대 3개 (매칭되는 장르가 없으면 기본값 "드라마" 부여)
        - feature : 점수 임계값을 넘은 작품 특성 목록 (해당 사항이 없으면 빈 리스트 [])
    - 최종 output
        - ```works_tagged.json```
    - ```evidence.json``` (태깅 디버깅용 파일)
        - id, name, genre, feature: 작품 기본 정보 및 최종 부여된 태그
        - fallback (boolean): 매칭된 장르가 없어서 기본값(드라마)으로 대체되었는지 여부
        - genre_scores, feature_scores: 1점 이상 획득한 라벨별 총점과 실제로 텍스트에서 매칭된 키워드 목록

- ```tag_check.py```
    - tag.py 결과물 확인
