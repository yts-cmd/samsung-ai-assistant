import os
import json
from datetime import datetime, timezone
from typing import List, Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import firebase_admin
from firebase_admin import credentials, firestore
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv(override=True)

if not firebase_admin._apps:
    sa_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    sa_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "serviceAccountKey.json")
    if sa_json:
        cred = credentials.Certificate(json.loads(sa_json))
    else:
        cred = credentials.Certificate(sa_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

base_url = os.getenv("OPENAI_BASE_URL", "https://copa.codyssey.kr/v1").strip()
api_key = os.getenv("OPENAI_API_KEY", "").strip()

openai_client = OpenAI(
    api_key=api_key,
    base_url=base_url if base_url else None,
    http_client=httpx.Client(verify=False, timeout=30.0)
)

app = FastAPI(title="삼성전자 AI 주가 분석 비서 API", version="1.0.0")

allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class DataItemCreate(BaseModel):
    date: str = Field(..., example="2026-01-02")
    value: float = Field(..., example=118000)
    memo: Optional[str] = Field("", example="신규 종가 기록")


class DataItemUpdate(BaseModel):
    date: Optional[str] = None
    value: Optional[float] = None
    memo: Optional[str] = None


class ChatMessage(BaseModel):
    role: str
    content: str


class ConversationCreate(BaseModel):
    title: Optional[str] = "새 대화"
    messages: List[ChatMessage] = []


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


def compute_summary():
    docs = db.collection("data").order_by("date").stream()
    items = [doc.to_dict() for doc in docs]
    if not items:
        return {
            "period": "데이터 없음",
            "count": 0,
            "metrics": {"average": 0, "max": 0, "min": 0},
            "trend": "데이터 부족"
        }
    values = [float(x["value"]) for x in items]
    period = f"{items[0]['date']} ~ {items[-1]['date']}"
    avg_val = round(sum(values) / len(values), 1)
    max_val = max(values)
    min_val = min(values)

    if len(values) >= 20:
        recent_avg = sum(values[-10:]) / 10
        prev_avg = sum(values[-20:-10]) / 10
        diff_pct = round(((recent_avg - prev_avg) / prev_avg) * 100, 2)
        direction = "상승" if diff_pct > 0 else ("하락" if diff_pct < 0 else "유지")
        trend = f"{direction} (최근 구간 {diff_pct:+.2f}%)"
    else:
        diff_pct = round(((values[-1] - values[0]) / values[0]) * 100, 2) if values[0] else 0
        trend = f"변화율 {diff_pct:+.2f}%"

    return {
        "period": period,
        "count": len(items),
        "metrics": {
            "average": avg_val,
            "max": max_val,
            "min": min_val,
            "latest": values[-1]
        },
        "trend": trend
    }


@app.get("/")
def root():
    return {"status": "ok", "service": "Samsung AI Assistant API", "base_url": base_url}


@app.get("/api/data/summary")
def get_data_summary():
    return compute_summary()


@app.get("/api/data")
def list_data(limit: int = 100):
    docs = db.collection("data").order_by("date", direction=firestore.Query.DESCENDING).limit(limit).stream()
    result = []
    for d in docs:
        item = d.to_dict()
        item["id"] = d.id
        result.append(item)
    return result


@app.post("/api/data")
def create_data(item: DataItemCreate):
    doc_ref = db.collection("data").document()
    payload = {"date": item.date, "value": item.value, "memo": item.memo or ""}
    doc_ref.set(payload)
    return {"id": doc_ref.id, **payload}


@app.put("/api/data/{item_id}")
def update_data(item_id: str, item: DataItemUpdate):
    doc_ref = db.collection("data").document(item_id)
    if not doc_ref.get().exists:
        raise HTTPException(status_code=404, detail="데이터를 찾을 수 없습니다.")
    update_fields = {k: v for k, v in item.model_dump().items() if v is not None}
    doc_ref.update(update_fields)
    updated = doc_ref.get().to_dict()
    updated["id"] = item_id
    return updated


@app.delete("/api/data/{item_id}")
def delete_data(item_id: str):
    doc_ref = db.collection("data").document(item_id)
    if not doc_ref.get().exists:
        raise HTTPException(status_code=404, detail="데이터를 찾을 수 없습니다.")
    doc_ref.delete()
    return {"deleted": True, "id": item_id}


@app.post("/api/conversations")
def create_conversation(conv: ConversationCreate):
    doc_ref = db.collection("conversations").document()
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "title": conv.title,
        "messages": [m.model_dump() for m in conv.messages],
        "updated_at": now
    }
    doc_ref.set(payload)
    return {"id": doc_ref.id, **payload}


@app.get("/api/conversations")
def list_conversations():
    docs = db.collection("conversations").order_by("updated_at", direction=firestore.Query.DESCENDING).stream()
    result = []
    for d in docs:
        data = d.to_dict()
        result.append({
            "id": d.id,
            "title": data.get("title", "대화"),
            "updated_at": data.get("updated_at", ""),
            "message_count": len(data.get("messages", []))
        })
    return result


@app.get("/api/conversations/{conv_id}")
def get_conversation(conv_id: str):
    doc = db.collection("conversations").document(conv_id).get()
    if not doc.exists:
        raise HTTPException(status_code=404, detail="대화를 찾을 수 없습니다.")
    data = doc.to_dict()
    data["id"] = doc.id
    return data


@app.delete("/api/conversations/{conv_id}")
def delete_conversation(conv_id: str):
    doc_ref = db.collection("conversations").document(conv_id)
    if not doc_ref.get().exists:
        raise HTTPException(status_code=404, detail="대화를 찾을 수 없습니다.")
    doc_ref.delete()
    return {"deleted": True, "id": conv_id}


@app.post("/api/chat")
def chat_with_ai(req: ChatRequest):
    summary = compute_summary()

    system_prompt = f"""당신은 삼성전자 주가 시계열 데이터 분석 AI 비서입니다.
[사용자 데이터 요약]
- 데이터 기간: {summary['period']}
- 총 레코드: {summary['count']}개
- 주요 지표: 평균가 {summary['metrics']['average']:,.0f}원, 최고가 {summary['metrics']['max']:,.0f}원, 최저가 {summary['metrics']['min']:,.0f}원, 최근가 {summary['metrics'].get('latest', 0):,.0f}원
- 최근 트렌드: {summary['trend']}

위 실제 데이터베이스 요약 수치를 근거로 사용자 질문에 명확하고 친절하게 답변하세요. 과도한 투자 권유는 피하고 데이터 기반 인사이트를 제공하세요."""

    history = []
    conv_ref = None
    if req.conversation_id:
        conv_ref = db.collection("conversations").document(req.conversation_id)
        snap = conv_ref.get()
        if snap.exists:
            history = snap.to_dict().get("messages", [])

    messages_for_gpt = [{"role": "system", "content": system_prompt}]
    for m in history[-6:]:
        messages_for_gpt.append({"role": m["role"], "content": m["content"]})
    messages_for_gpt.append({"role": "user", "content": req.message})

    # 코디세이 사용 가능 모델 순차 시도 (502 공급자 오류 자동 우회)
    candidate_models = ["gpt-5-mini", "gpt-5.4-mini", "gemini-3-flash"]
    reply = None
    last_err = None

    for model_name in candidate_models:
        try:
            completion = openai_client.chat.completions.create(
                model=model_name,
                messages=messages_for_gpt,
                max_tokens=600
            )
            reply = completion.choices[0].message.content
            if reply:
                break
        except Exception as e:
            last_err = e
            continue

    if not reply:
        raise HTTPException(status_code=500, detail=f"AI 모델 호출 실패: {repr(last_err)}")

    now = datetime.now(timezone.utc).isoformat()
    updated_messages = history + [
        {"role": "user", "content": req.message},
        {"role": "assistant", "content": reply}
    ]

    if conv_ref and conv_ref.get().exists:
        conv_ref.update({"messages": updated_messages, "updated_at": now})
        conv_id = req.conversation_id
    else:
        new_ref = db.collection("conversations").document()
        title = req.message[:20] + ("..." if len(req.message) > 20 else "")
        new_ref.set({
            "title": title,
            "messages": updated_messages,
            "updated_at": now
        })
        conv_id = new_ref.id

    return {
        "conversation_id": conv_id,
        "reply": reply,
        "summary": summary
    }