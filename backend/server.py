"""FastAPI server for practice24x7 backend."""

import hashlib
import hmac
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_tutor import ask_question_doubt, chat_with_tutor, generate_cheatsheet, transcribe_audio
from config import FRONTEND_DIR, IMAGES_DIR, OWNER_ID, OWNER_PASS, PAGES_DIR
from tracker_db import (
    create_mock_test,
    create_or_get_user,
    finish_mock_test,
    get_attempt_history,
    get_chapters,
    get_chat_history,
    get_leaderboard,
    get_next_question,
    get_owner_overview,
    get_progress_summary,
    get_subjects_summary,
    get_weak_chapters,
    init_db,
    list_users,
    record_attempt,
    toggle_bookmark,
)

init_db()

app = FastAPI(title="practice24x7 API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

IMAGES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")
PAGES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/pages", StaticFiles(directory=str(PAGES_DIR)), name="pages")


class UserCreate(BaseModel):
    name: str
    daily_goal: int = 30


class AttemptSubmit(BaseModel):
    user_id: int
    question_id: int
    selected_option: Optional[int] = None
    time_spent_sec: int = 0
    mock_test_id: Optional[int] = None


class BookmarkToggle(BaseModel):
    user_id: int
    question_id: int
    note: str = ""


class MockTestCreate(BaseModel):
    user_id: int
    title: str = "NEET Custom Mock"
    subject_filter: str = "all"
    num_questions: int = 20
    duration_sec: int = 1200


class DoubtRequest(BaseModel):
    user_id: int
    question_id: int
    doubt: str = "Explain this question step by step."


class ChatRequest(BaseModel):
    user_id: int
    message: str
    question_id: Optional[int] = None


class OwnerLogin(BaseModel):
    owner_id: str
    password: str


def _owner_token() -> str:
    return hashlib.sha256(f"{OWNER_ID}:{OWNER_PASS}:practice24x7".encode()).hexdigest()


@app.get("/health")
def health():
    return {"status": "ok", "subjects": get_subjects_summary()}


@app.get("/users")
def api_list_users():
    return list_users()


@app.post("/users")
def api_create_user(body: UserCreate):
    return create_or_get_user(body.name, body.daily_goal)


@app.get("/subjects")
def api_subjects():
    return get_subjects_summary()


@app.get("/chapters")
def api_chapters(subject: str, user_id: Optional[int] = None):
    return get_chapters(subject, user_id)


@app.get("/pyq/next")
def api_next_question(user_id: int, chapter_id: int, mode: str = "unattempted", offset: int = 0):
    q = get_next_question(user_id, chapter_id, mode=mode, offset=offset)
    if not q:
        return {"done": True, "question": None}
    return {"done": False, "question": q}


@app.post("/pyq/submit")
def api_submit(body: AttemptSubmit):
    try:
        return record_attempt(
            body.user_id,
            body.question_id,
            body.selected_option,
            body.time_spent_sec,
            body.mock_test_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/pyq/bookmark")
def api_bookmark(body: BookmarkToggle):
    return {"bookmarked": toggle_bookmark(body.user_id, body.question_id, body.note)}


@app.post("/mock-test/create")
def api_create_mock(body: MockTestCreate):
    return create_mock_test(
        body.user_id, body.title, body.subject_filter, body.num_questions, body.duration_sec
    )


@app.post("/mock-test/{mock_test_id}/finish")
def api_finish_mock(mock_test_id: int):
    return finish_mock_test(mock_test_id)


@app.get("/tracker/summary")
def api_summary(user_id: int):
    return get_progress_summary(user_id)


@app.get("/tracker/history")
def api_history(
    user_id: int,
    subject: Optional[str] = None,
    chapter_id: Optional[int] = None,
    status: str = "all",
    limit: int = 50,
):
    return get_attempt_history(user_id, subject, chapter_id, status, limit)


@app.get("/tracker/weak-chapters")
def api_weak(user_id: int):
    return get_weak_chapters(user_id)


@app.get("/tracker/leaderboard")
def api_leaderboard():
    return get_leaderboard()


@app.post("/owner/login")
def api_owner_login(body: OwnerLogin):
    ok_id = hmac.compare_digest(body.owner_id.strip(), OWNER_ID)
    ok_pw = hmac.compare_digest(body.password, OWNER_PASS)
    if not (ok_id and ok_pw):
        raise HTTPException(status_code=401, detail="Invalid Owner ID or Password")
    return {"ok": True, "token": _owner_token()}


@app.get("/owner/overview")
def api_owner_overview(recent_limit: int = 25, x_owner_token: Optional[str] = Header(default=None)):
    if not x_owner_token or not hmac.compare_digest(x_owner_token, _owner_token()):
        raise HTTPException(status_code=401, detail="Owner authentication required")
    return get_owner_overview(recent_limit)


@app.post("/ai/ask")
def api_ask_doubt(body: DoubtRequest):
    return ask_question_doubt(body.user_id, body.question_id, body.doubt)


@app.post("/ai/chat")
def api_chat(body: ChatRequest):
    return chat_with_tutor(body.user_id, body.message, body.question_id)


@app.get("/ai/chat/history")
def api_chat_history(user_id: int, limit: int = 20):
    return get_chat_history(user_id, limit)


@app.post("/ai/cheatsheet")
def api_cheatsheet(chapter_id: int):
    return generate_cheatsheet(chapter_id)


@app.post("/ai/voice-transcribe")
async def api_voice_transcribe(file: UploadFile = File(...)):
    try:
        audio_bytes = await file.read()
        text = transcribe_audio(audio_bytes, filename=file.filename or "voice.webm")
        return {"text": text}
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
