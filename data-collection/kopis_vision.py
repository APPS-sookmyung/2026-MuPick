"""
Claude 비전 API로 공연 상세 이미지(styurls)에서 줄거리를 직접 추출한다.

  pip install anthropic python-dotenv requests pillow tqdm
  .env 에  ANTHROPIC_API_KEY=발급받은키  를 적어둔다.

입력
  data/works.json            : styurls 가 들어 있는 공연 목록 (--src 로 변경 가능)
  data/vision_result.jsonl   : 이미 처리된 공연. 여기 들어 있는 work_id 는 건너뛴다.

사용법
  python kopis_vision.py --limit 3                     # 남은 공연 중 3건만 테스트
  python kopis_vision.py                               # 남은 공연 전체
  python kopis_vision.py --model claude-haiku-5-5 --out data/vision_haiku.jsonl --limit 10

옵션
  --src data/works_1.json      입력 파일 (기본 works.json)
  --model                 모델 (기본 claude-sonnet-5-5, 저렴하게는 claude-haiku-5-5)
  --width 700             이미지 가로 폭(px). 작을수록 입력 토큰이 줄어든다 (기본 1000)
  --max-chunks 10         작품당 이미지 조각 상한. 줄거리는 보통 위쪽에 있으므로 하단을 잘라낸다
  --out FILE              결과 저장 파일 (기본 vision_result.jsonl)
  --limit N               처리할 건수 제한
  --no-intro              작품소개(intro)는 뽑지 않고 줄거리만 추출 (출력 토큰 절약)
  --only W0118 W0042      지정한 work_id 만 처리 (재시도용). 이미 처리된 건은 여전히 건너뛴다

건너뛰기 규칙
  vision_result.jsonl 과 --out 파일에 이미 있는 work_id 는 모두 제외한다.
  (다른 모델/설정으로 --out 을 따로 지정해도 vision_result.jsonl 에 있는 건은 다시 하지 않는다)
  실패한 건은 저장하지 않으므로, 같은 명령을 다시 실행하면 그 건만 재시도한다.
"""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import anthropic
import requests
from anthropic import Anthropic
from dotenv import load_dotenv
from PIL import Image
from tqdm import tqdm

load_dotenv()
Image.MAX_IMAGE_PIXELS = None

DEFAULT_OUT = "data/vision_result.jsonl"
IMG_DIR = Path("images")  # 이미 받은 이미지 캐시 재사용
DEFAULT_MODEL = "claude-sonnet-5-5"
CHUNK_H = 1400     # 세로 분할 높이
OVERLAP = 100      # 분할 경계 겹침
API_MAX_IMAGES = 100  # 요청 1건당 이미지 상한
MAX_OUTPUT_TOKENS = 8192  # 응답 최대 토큰 (실제 생성된 만큼만 과금됨)
HEADERS = {"User-Agent": "Mozilla/5.0"}

old_intro = "- intro: 작품 소개, 기획의도, 홍보 문구 등 줄거리와 별개의 소개 글\n"

PROMPT = """위 이미지들은 한국 공연의 상세 정보 이미지를 위에서 아래 순서로 세로 분할한 조각입니다. 인접한 조각은 경계에서 약 100px 겹치며, 원본 이미지가 여러 장 이어져 있을 수도 있습니다.

공연 제목: __NAME__

아래 __FIELDS__를 이미지에 적힌 글자 그대로 옮겨 적어 주세요.
- synopsis: 줄거리(시놉시스, 스토리) 본문
__INTRO_LINE__
규칙:
- 요약, 의역, 교정, 보충을 하지 말고 보이는 글자 그대로 옮깁니다. 읽을 수 없는 부분은 [불명]으로 표시합니다.
- 조각 경계에서 겹쳐 중복된 문장은 한 번만 씁니다.
- 출연진/캐스팅, 스태프, 티켓 가격, 일정, 예매·환불·유의사항, 주최·후원 정보, 관람 후기 인용은 포함하지 않습니다.
- 해당 내용이 이미지에 없으면 빈 문자열("")로 둡니다. 없는 내용을 지어내지 않습니다.
- 문단 구분은 줄바꿈으로 유지합니다.

반드시 아래 형식의 JSON 객체 하나만 출력하세요. 다른 설명이나 코드 블록 표시는 쓰지 마세요.
__JSON_FORMAT__"""


def build_prompt(name: str, with_intro: bool) -> str:
    if with_intro:
        fields, intro_line, fmt = "두 가지", old_intro, '{"synopsis": "...", "intro": "..."}'
    else:
        fields, intro_line, fmt = "내용", "", '{"synopsis": "..."}'
    return (
        PROMPT.replace("__NAME__", name)
        .replace("__FIELDS__", fields)
        .replace("__INTRO_LINE__", intro_line)
        .replace("__JSON_FORMAT__", fmt)
    )


# ───────────────────────── 이미지 준비 ─────────────────────────
def download(url: str) -> Path | None:
    fp = IMG_DIR / (hashlib.md5(url.encode()).hexdigest() + ".img")
    if fp.exists() and fp.stat().st_size > 0:
        return fp
    IMG_DIR.mkdir(exist_ok=True)
    candidates = [url.replace("http://", "https://", 1), url] if url.startswith("http://") else [url]
    last = None
    for u in candidates:
        try:
            r = requests.get(u, headers=HEADERS, timeout=30)
            r.raise_for_status()
            if r.content:
                fp.write_bytes(r.content)
                return fp
        except Exception as e:
            last = e
    print(f"[download fail] {url} {last}", file=sys.stderr)
    return None


def to_chunks(fp: Path, max_width: int):
    """이미지 1장 -> 세로 분할된 PIL 이미지 조각들"""
    img = Image.open(fp).convert("RGB")
    if img.width > max_width:
        img = img.resize((max_width, int(img.height * max_width / img.width)), Image.LANCZOS)
    w, h = img.size
    y = 0
    while y < h:
        yield img.crop((0, y, w, min(y + CHUNK_H, h)))
        if y + CHUNK_H >= h:
            break
        y += CHUNK_H - OVERLAP


def encode(chunk: Image.Image) -> dict:
    buf = io.BytesIO()
    chunk.save(buf, format="JPEG", quality=88)
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(buf.getvalue()).decode(),
        },
    }


def build_blocks(urls: list[str], max_width: int, max_chunks: int) -> tuple[list[dict], int]:
    """(이미지 블록 목록, 잘려나간 조각 수). max_chunks 에 도달하면 이후 조각은 만들지 않는다."""
    blocks, dropped = [], 0
    for url in urls:  # styurls 순서 유지
        fp = download(url)
        if not fp:
            continue
        try:
            for c in to_chunks(fp, max_width):
                if len(blocks) < max_chunks:
                    blocks.append(encode(c))
                else:
                    dropped += 1
        except Exception as e:
            print(f"[image fail] {url} {e}", file=sys.stderr)
    return blocks, dropped


# ───────────────────────── 호출 ─────────────────────────
def parse_json(text: str) -> dict | None:
    text = text.strip()
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e == -1:
        return None
    try:
        return json.loads(text[s : e + 1])
    except json.JSONDecodeError:
        return None


class ExtractError(RuntimeError):
    """추출 실패. 요청 자체는 진행되어 토큰이 쓰인 경우 usage 를 함께 담는다."""

    def __init__(self, msg: str, input_tokens: int = 0, output_tokens: int = 0):
        super().__init__(msg)
        self.input_tokens, self.output_tokens = input_tokens, output_tokens


_decoder = json.JSONDecoder()


def salvage_field(raw: str, key: str) -> tuple[str, bool]:
    """잘리거나 깨진 JSON 응답에서 문자열 필드 하나를 건져낸다. 반환: (값, 끝까지 온전한지)"""
    m = re.search(r'"%s"\s*:\s*"' % re.escape(key), raw)
    if not m:
        return "", False
    start = m.end() - 1  # 여는 따옴표 위치
    try:
        val, _ = _decoder.raw_decode(raw[start:])  # 닫는 따옴표까지 온전한 경우
        return val.strip(), True
    except json.JSONDecodeError:
        pass
    body = raw[start + 1 :]  # 중간에 잘린 경우: 불완전한 이스케이프만 정리하고 최대한 살린다
    body = re.sub(r"\\u[0-9a-fA-F]{0,3}$", "", body)
    trailing = len(body) - len(body.rstrip("\\"))
    if trailing % 2 == 1:
        body = body[:-1]
    try:
        return json.loads('"' + body + '"').strip(), False
    except json.JSONDecodeError:
        return "", False


def extract(client: Anthropic, model: str, name: str, urls: list[str], max_width: int, max_chunks: int, with_intro: bool = True) -> dict:
    blocks, dropped = build_blocks(urls, max_width, max_chunks)
    if not blocks:
        raise RuntimeError("사용 가능한 이미지가 없음")
    if dropped:
        print(f"[info] {name}: 조각 {len(blocks) + dropped}개 중 앞 {len(blocks)}개만 사용", file=sys.stderr)

    resp = client.messages.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        messages=[
            {
                "role": "user",
                "content": blocks + [{"type": "text", "text": build_prompt(name, with_intro)}],
            }
        ],
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    truncated = resp.stop_reason == "max_tokens"
    parsed = parse_json(raw)
    recovered = False
    if parsed is not None:
        plot = parsed.get("synopsis", "").strip()
        intro = parsed.get("intro", "").strip()
    else:
        # 응답이 잘렸거나 JSON 형식이 깨진 경우: 줄거리가 온전히 있으면 거기서 건져낸다
        plot, plot_ok = salvage_field(raw, "synopsis")
        intro, _ = salvage_field(raw, "intro")
        if not plot_ok:
            # 줄거리 자체가 불완전하면 저장하지 않는다 -> 다시 실행하면 이 건만 재시도
            raise ExtractError(
                f"응답이 {'잘려서' if truncated else '깨져서'} 줄거리를 얻지 못함 (output_tokens={resp.usage.output_tokens})",
                resp.usage.input_tokens,
                resp.usage.output_tokens,
            )
        recovered = True
    return {
        "plot": plot,
        "intro": intro,
        "parse_ok": parsed is not None,
        "recovered": recovered,
        "truncated": truncated,
        "raw": raw if parsed is None else "",
        "n_chunks": len(blocks),
        "dropped_chunks": dropped,
        "width": max_width,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "model": model,
    }


def done_ids(*paths: Path) -> set:
    ids = set()
    for p in paths:
        if not p.exists():
            continue
        for l in p.open(encoding="utf-8"):
            try:
                ids.add(json.loads(l)["work_id"])
            except (json.JSONDecodeError, KeyError):
                print(f"[warn] {p} 의 손상된 줄을 무시합니다: {l[:40]!r}", file=sys.stderr)
    return ids


def is_fatal(e: Exception) -> bool:
    """재시도해도 소용없는 오류: 인증, 권한, 크레딧(결제) 문제"""
    if isinstance(e, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return True
    if isinstance(e, anthropic.APIStatusError):
        msg = str(e).lower()
        return e.status_code in (401, 402, 403) or (e.status_code == 400 and ("credit" in msg or "billing" in msg))
    return False


MAX_CONSECUTIVE_FAILS = 5


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", default="data/works.json", help="styurls 가 들어있는 공연 목록")
    p.add_argument("--out", default=DEFAULT_OUT, help="결과 jsonl 파일")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--width", type=int, default=1000, help="이미지 가로 폭(px)")
    p.add_argument("--max-chunks", type=int, default=API_MAX_IMAGES, help="작품당 이미지 조각 상한")
    p.add_argument("--limit", type=int, default=None, help="처리할 건수 제한")
    p.add_argument("--only", nargs="+", metavar="WORK_ID", help="지정한 work_id 만 처리")
    p.add_argument("--no-intro", action="store_true", help="작품소개(intro)는 뽑지 않고 줄거리만 추출 (출력 토큰 절약)")
    a = p.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit(".env 또는 환경변수에 ANTHROPIC_API_KEY 를 설정하세요.")
    a.max_chunks = min(a.max_chunks, API_MAX_IMAGES)

    works = json.load(open(a.src, encoding="utf-8"))
    n_with = sum(1 for w in works if w.get("styurls"))
    if n_with == 0:
        raise SystemExit(f"{a.src} 에 styurls 가 없습니다. styurls 가 들어있는 파일을 --src 로 지정하세요.")

    out = Path(a.out)
    skip = done_ids(Path(DEFAULT_OUT), out)  # 기존 결과 + 이번 출력 파일에 있는 건 제외
    targets = [w for w in works if w.get("styurls") and w["work_id"] not in skip]
    if a.only:
        unknown = set(a.only) - {w["work_id"] for w in works}
        if unknown:
            raise SystemExit(f"{a.src} 에 없는 work_id: {sorted(unknown)}")
        already = set(a.only) & skip
        if already:
            print(f"[info] 이미 처리되어 건너뜀: {sorted(already)}")
        targets = [w for w in targets if w["work_id"] in set(a.only)]
    print(f"전체 {len(works)}건 | styurls 있음 {n_with} | 이미 처리됨 {len(skip)} | 이번 대상 {len(targets)}")
    if a.limit:
        targets = targets[: a.limit]
    if not targets:
        print("처리할 공연이 없습니다.")
        return
    print(f"처리 {len(targets)}건 | 모델 {a.model} | 폭 {a.width}px | 조각 상한 {a.max_chunks} | 저장 {out}")

    # 이전 실행이 강제 종료되어 마지막 줄이 줄바꿈 없이 끝났다면, 새 결과가 그 줄에 붙지 않도록 줄바꿈을 넣는다
    if out.exists() and out.stat().st_size > 0:
        with out.open("rb") as rf:
            rf.seek(-1, 2)
            if rf.read(1) != b"\n":
                with out.open("a", encoding="utf-8") as wf:
                    wf.write("\n")

    client = Anthropic(max_retries=3, timeout=180)
    ok = tin = tout = fails = 0
    stopped = ""
    with out.open("a", encoding="utf-8") as f:
        for w in tqdm(targets, desc="vision"):
            try:
                r = extract(client, a.model, w["name"], w["styurls"], a.width, a.max_chunks, not a.no_intro)
            except Exception as e:
                print(f"[fail] {w['work_id']} {w['name']} {e}", file=sys.stderr)
                if isinstance(e, ExtractError):  # 저장은 안 했지만 토큰은 쓰였으므로 합계에 포함
                    tin += e.input_tokens
                    tout += e.output_tokens
                if is_fatal(e):
                    stopped = "크레딧 부족 또는 인증/권한 오류로 중단했습니다. 해결 후 같은 명령을 다시 실행하면 이어서 진행합니다."
                    break
                fails += 1
                if fails >= MAX_CONSECUTIVE_FAILS:
                    stopped = f"{MAX_CONSECUTIVE_FAILS}건 연속 실패로 중단했습니다. 같은 명령을 다시 실행하면 실패한 건부터 재시도합니다."
                    break
                continue  # 저장하지 않으므로 재실행 시 다시 시도
            fails = 0
            f.write(json.dumps({"work_id": w["work_id"], "id": w["id"], "name": w["name"], **r}, ensure_ascii=False) + "\n")
            f.flush()
            ok += 1
            tin += r["input_tokens"]
            tout += r["output_tokens"]

    if stopped:
        print(f"\n[중단] {stopped}")
    print(f"\n완료 {ok}/{len(targets)}건 | 토큰 입력 {tin:,} / 출력 {tout:,} (실패한 요청 포함)"
          + (f" | 성공 건당 평균 입력 {tin // ok:,} / 출력 {tout // ok:,}" if ok else ""))


if __name__ == "__main__":
    main()