#!/usr/bin/env python3
"""works.json 의 intro + plot 을 파싱해 genre / feature 속성을 추가한다.

사용법: python tag.py data/works.json data/works_tagged.json [data/evidence.json]

점수 방식
  - 규칙(정규식) 하나가 텍스트에 1회 이상 매칭되면 그 규칙의 weight 만큼 가산 (같은 규칙은 중복 가산 X)
  - strong = 2점, weak = 1점
  - 라벨별 임계값(THRESHOLD) 이상이면 태그 부여
  - 장르는 점수 상위 최대 3개, 아무 장르도 못 받으면 '드라마'를 기본값으로 부여
"""
import json
import re
import sys

I = re.I

# 전처리
# 스태프 크레딧·수상 이력·동사형 '조명하다' 등 오탐 원인을 제거
_CREDIT_WORDS = r"(?:무대|조명|영상|음향|의상|안무|음악|연출|분장|소품|특수효과)"
RE_LISTING = re.compile(rf"{_CREDIT_WORDS}(?:\s*[,·/、]\s*{_CREDIT_WORDS}){{2,}}")
RE_NOISE = re.compile(
    r"(?:연출|안무|조명|무대|음향|의상|작곡|극본|음악|작사)상"
    r"|(?:연출|안무|조명|무대|음향|작곡|작사)(?:가|감독)"
    r"|음악감독|재조명|조명(?=[한하했된될받])"
)


def clean(text: str) -> str:
    text = RE_LISTING.sub(" ‹나열› ", text)  # 'A, B, C, D' 식 요소 나열은 별도 신호로 치환
    text = RE_NOISE.sub(" ", text)
    return text


# 규칙 
S, W = 2, 1  # strong / weak
ROCK_PRE = r"(?:^|[\s'\"‘“(<\[])"  # '록' 앞 경계 (기록·수록·허락 등 오탐 제거: 공백 포함 규칙)

GENRE_RULES = {
    "로맨스": [
        (S, r"로맨스|로맨틱|러브\s?스토리|첫사랑|짝사랑|멜로(?!디)"),
        (W, r"연인|연애|사랑에 빠|사랑하게|서로를 사랑|사랑 ?이야기|설렘|설레"),
    ],
    # '블랙코미디'는 코미디가 아니라 풍자로 분류 (lookbehind 로 제외)
    "코미디": [
        (S, r"(?<!블랙)(?<!블랙 )코미디|코믹|폭소|시트콤|개그"),
        (W, r"유쾌|웃음|웃기|배꼽|해학|익살|엉뚱"),
    ],
    # 풍자·블랙코미디·사회비판 계열 (예: 시카고, 미드나잇, 스위니토드)
    "풍자": [
        (S, r"풍자|블랙\s?코미디|블랙\s?유머|부조리극|사회\s?비판|권선징악(?:은| 따윈|따윈)\s?없"),
        (W, r"냉소|조롱|위선|패러디|아이러니|부조리|비꼬|날카로운"),
    ],
    "스릴러": [
        (S, r"스릴러|미스터리|추리|서스펜스|범인|살인|연쇄|좀비|호러|공포|괴담|수사|도난|납치|범죄"),
        (W, r"사건|반전|긴장감|심리전|추격"),
    ],
    "드라마": [
        (S, r"휴먼\s?드라마|가족\s?드라마|성장\s?드라마|감동\s?드라마|감동 실화"),
        (W, r"(?<![A-Za-z])드라마(?!틱)"),
        (W, r"감동|눈물|울림|위로|상처|치유|인생"),
    ],
    # 사용자 지정: "쇼 뮤지컬"
    "쇼뮤지컬": [
        (S, r"쇼\s?뮤지컬"),
        (W, r"레뷰|버라이어티|화려한 쇼|쇼 무대"),
    ],
    # 사용자 지정: " 록", " 락", "Rock"  → 약한 신호(1점). 강한 신호(록 뮤지컬/사운드/밴드 등)는 2점
    "록뮤지컬": [
        (S, ROCK_PRE + r"[록락]\s?(?:뮤지컬|사운드|밴드|넘버|음악|비트|오페라|스피릿|밴드)"
            r"|rock\s?(?:musical|sound|band|opera)|록밴드|글램\s?록|팝\s?록|하드\s?록|펑크\s?록|헤비메탈"),
        (W, ROCK_PRE + r"[록락]|rock"),
    ],
    # 사용자 지정: "주크박스", "쥬크박스"
    "주크박스 뮤지컬": [
        (S, r"주크박스|쥬크박스|jukebox"),
        (S, r"(?:명곡|히트곡|대표곡|노래|곡들?)(?:으로|들로)\s?(?:구성|만든|엮)"),
    ],
    # 추가 제안
    "판타지": [
        (S, r"판타지|마법|동화|환상(?:적|의|속)|타임\s?슬립"),
        (W, r"요정|마녀|저승|유령|이상한 나라|신화|왕국"),
    ],
    "역사/사극": [
        (S, r"사극|조선|고려|삼국|대한제국|일제강점|독립운동|임진왜란|역사적|실존 ?인물"),
        (W, r"역사|왕조|전쟁|독립|\b1[5-9]\d\d년"),
    ],
    "종교": [
        (S, r"성경|하나님|예수|그리스도|기독교|크리스천|교회|복음|선교|신앙|성령|십자가|요한계시록|천주교|가톨릭|성당|수녀"
            r"|불교|붓다|석가모니|사찰|스님|종교|설교|순교|구도자"),
        (W, r"기도|구원|천국|천사|속죄|참회|영혼|성스러|(?<![가-힣])신(?:의|이)(?![가-힣])"),
    ],
    "SF": [
        (S, r"(?<![A-Za-z])SF(?![A-Za-z])|우주|디스토피아|로봇|인공지능|(?<![A-Za-z])AI(?![A-Za-z])|바이러스"),
        (W, r"미래|행성|외계"),
    ],
    "가족/어린이": [
        (S, r"가족\s?뮤지컬|어린이|온\s?가족|아이들과|동심|아동"),
        (W, r"아이들|엄마|아빠"),
    ],
    "퍼포먼스/넌버벌": [
        (S, r"넌버벌|논버벌|무언극|대사 없이|라이브 쇼|쇼의 결정체|서커스|마술|일루전"),
        (W, r"퍼포먼스|무용|댄스|K-?POP"),
    ],
}

FEATURE_RULES = {
    "서사성": [
        (S, r"탄탄한\s?(?:서사|스토리|구성|이야기)|대서사|서사시|서사극|드라마틱한 서사|입체적인 서사"
            r"|치밀한\s?(?:구성|스토리)|실화\s?(?:기반|바탕)|파란만장"),
        (W, r"서사"),
        (W, r"여정|운명|반전|실화|스토리"),
    ],
    "음악성": [
        (S, r"명곡|명품 넘버|중독성 있는|선율|작곡|오케스트라|라이브 (?:연주|밴드)|하모니|OST|사운드트랙|화음"
            r"|아카펠라|합창|아름다운 (?:음악|멜로디)"),
        (W, r"넘버(?!스)"),
        (W, r"음악|멜로디|사운드|밴드|재즈|클래식|발라드|보컬|가창"),
    ],
    "연출 중심": [
        (S, r"(?:감각적|섬세|독창적|스타일리시|미니멀|혁신적|독보적|파격적|세련된|실험적|독특한|참신한|색다른|무대|LED|공간)\w{0,3}\s?연출"
            r"|연출력|연출 미학|연출의 정수|연출 기법|미장센|메타\s?(?:연극|극)|극중극|1인극|2인극|1인\s?다역|오브제"),
    ],
    "시각적 요소": [
        (S, r"영상미|프로젝션|프로젝터|미디어\s?아트|미디어 (?:인터렉티브|이펙트|기술)|LED|홀로그[램래]|비주얼|스펙터클"
            r"|화려한 (?:무대|의상|조명|영상|세트)|무대 (?:디자인|장치|영상)|세트 디자인|플라잉|특수효과|VFX|무빙 패널"),
        (W, r"영상|조명|의상|세트|‹나열›|미디어"),
    ],
    # 추가 제안
    "라이브 연주": [
        (S, r"라이브 (?:연주|밴드|음악)|오케스트라|\d+인조|\d+인의 (?:밴드|연주)|직접 연주|생연주|현악"),
        (W, r"밴드|라이브"),
    ],
    "퍼포먼스·안무": [
        (S, r"군무|탭\s?댄스|컨템포러리|역동적인 안무|감각적인 안무|퍼포먼스"),
        (W, r"안무|댄스|무용|발레|춤"),
    ],
}

THRESHOLD = {
    # 장르 (기본 2)
    "드라마": 3,
    # 특성: 거의 모든 뮤지컬에 해당하는 항목은 임계값을 높게
    "서사성": 2,
    "음악성": 3,
    "시각적 요소": 2,
}
DEFAULT_THRESHOLD = 2
MAX_GENRES = 3
FALLBACK_GENRE = "드라마"


def score(text, rules):
    """라벨별 (점수, 매칭 키워드 목록) 반환"""
    out = {}
    for label, rs in rules.items():
        total, hits = 0, []
        for weight, pat in rs:
            found = {m.group(0).strip() for m in re.finditer(pat, text, I)}
            if found:
                total += weight
                hits += sorted(found)
        if label == "로맨스":  # '사랑' 은 흔하므로 3회 이상일 때만 약한 신호
            n = text.count("사랑")
            if n >= 3:
                total += 1
                hits.append(f"사랑×{n}")
        out[label] = (total, hits)
    return out


def tag_work(work):
    text = clean((work.get("intro") or "") + "\n" + (work.get("plot") or ""))
    g, f = score(text, GENRE_RULES), score(text, FEATURE_RULES)

    ranked = sorted(
        (l for l, (s, _) in g.items() if s >= THRESHOLD.get(l, DEFAULT_THRESHOLD)),
        key=lambda l: -g[l][0],
    )[:MAX_GENRES]
    fallback = not ranked
    if fallback:
        ranked = [FALLBACK_GENRE]
    # 원래 정의 순서로 정렬해 출력 안정화
    order = list(GENRE_RULES)
    genres = sorted(ranked, key=order.index)

    feats = [l for l in FEATURE_RULES if f[l][0] >= THRESHOLD.get(l, DEFAULT_THRESHOLD)]
    return genres, feats, fallback, g, f


def main(src, dst, evid=None):
    works = json.load(open(src, encoding="utf-8"))
    evidence = []
    for w in works:
        genres, feats, fb, g, f = tag_work(w)
        w["genre"], w["feature"] = genres, feats
        w["genre_fallback"] = fb
        evidence.append({
            "id": w["id"], "name": w["name"], "genre": genres, "feature": feats, "fallback": fb,
            "genre_scores": {k: {"score": s, "hits": h} for k, (s, h) in g.items() if s},
            "feature_scores": {k: {"score": s, "hits": h} for k, (s, h) in f.items() if s},
        })
    json.dump(works, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
    if evid:
        json.dump(evidence, open(evid, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return works


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "data/works.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "data/works_tagged.json"
    evid = sys.argv[3] if len(sys.argv) > 3 else None
    main(src, dst, evid)