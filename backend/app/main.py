import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import ALLOWED_ORIGINS, GROQ_MODEL, MIDDLEWARE_ENABLED
from .service import run_chat

log = logging.getLogger("medguard")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="MedGuard Agent", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    title: str
    url: str


class TraceItem(BaseModel):
    layer: str
    action: str
    detail: str = ""
    ms: float = 0


class Flags(BaseModel):
    emergency: bool = False
    blocked: bool = False
    rewritten: bool = False


class ChatResponse(BaseModel):
    reply: str
    sources: list[Source] = []
    trace: list[TraceItem] = []
    flags: Flags = Flags()


@app.get("/health")
def health():
    return {"status": "ok", "model": GROQ_MODEL, "middleware_enabled": MIDDLEWARE_ENABLED}


# Plain `def` (not async): FastAPI runs it in a worker thread, so the blocking agent call
# doesn't freeze the server.
@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    try:
        return run_chat(req.session_id, req.message)
    except Exception:
        log.exception("agent call failed")
        raise HTTPException(status_code=502, detail="The model service failed. Please try again.")