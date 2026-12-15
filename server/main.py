import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import recommend

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://2026-mu-pick.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(recommend.router)

# JSON 데이터 파일 경로
DATA_PATH = Path(__file__).resolve().parent / "data" / "works_tagged.json"

# 공연 데이터 전체 조회
@app.get("/performances")
def get_performances():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        performances = json.load(f)

    return performances