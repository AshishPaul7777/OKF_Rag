"""
FastAPI RAG chatbot over the OKF Chroma index.

Run with: uvicorn main:app --reload
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app import db
from app.rag import answer_question

app = FastAPI(title="OKF RAG Chatbot", version="0.1.0")


class ChatRequest(BaseModel):
    question: str


class Source(BaseModel):
    title: str
    resource: str | None = None
    file_name: str | None = None
    type: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.on_event("startup")
def on_startup():
    db.init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question must not be empty")

    result = answer_question(question)
    return ChatResponse(answer=result["answer"], sources=result["sources"])
