"""4-Path Router, Context-First Doubt Solver, LLM Chat & Free Voice Transcription."""

import hashlib
import re
from typing import Any, Dict, List, Optional

from config import GROQ_API_KEY, GROQ_CHAT_MODEL, GROQ_ROUTER_MODEL, GROQ_WHISPER_MODEL
from tracker_db import (
    get_cached_ai,
    get_chat_history,
    get_conn,
    get_question_by_id,
    save_chat_message,
    set_cached_ai,
)

VALID_ROUTES = ("physics", "chemistry", "biology", "chitchat")

KEYWORD_ROUTES = {
    "physics": (
        "velocity", "acceleration", "force", "newton", "torque", "momentum", "gravity",
        "thermodynamics", "wave", "optics", "lens", "mirror", "current", "voltage",
        "resistance", "capacitor", "magnetic", "inductance", "photon", "atom", "nucleus",
        "semiconductor", "diode", "kinematics", "projectile", "friction", "joule", "watt",
    ),
    "chemistry": (
        "mole", "molarity", "atom", "orbital", "periodic", "bond", "hybridisation",
        "enthalpy", "entropy", "equilibrium", "ph", "redox", "oxidation", "alkane",
        "alkene", "alkyne", "benzene", "alcohol", "phenol", "aldehyde", "ketone",
        "amine", "electrochemistry", "nernst", "kinetics", "coordination", "ligand",
    ),
    "biology": (
        "cell", "mitosis", "meiosis", "dna", "rna", "gene", "photosynthesis",
        "respiration", "enzyme", "plant", "animal", "kingdom", "taxonomy", "species",
        "heart", "kidney", "nephron", "neuron", "hormone", "reproduction", "ecology",
        "ecosystem", "biodiversity", "bacteria", "virus", "fungi", "algae", "genetics",
    ),
}


def _get_groq_client():
    if not GROQ_API_KEY:
        return None
    from groq import Groq

    return Groq(api_key=GROQ_API_KEY)


def classify_route(query: str, question: Optional[Dict[str, Any]] = None) -> str:
    """Classify a query into one of: physics, chemistry, biology, chitchat."""
    if question and question.get("subject") in ("physics", "chemistry", "biology"):
        return question["subject"]

    q_lower = query.lower()
    scores = {
        subj: sum(1 for kw in kws if re.search(rf"\b{re.escape(kw)}\b", q_lower))
        for subj, kws in KEYWORD_ROUTES.items()
    }
    best_subj, best_score = max(scores.items(), key=lambda x: x[1])
    if best_score > 0:
        return best_subj

    client = _get_groq_client()
    if client:
        try:
            resp = client.chat.completions.create(
                model=GROQ_ROUTER_MODEL,
                temperature=0,
                max_tokens=10,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Classify the NEET student message into exactly ONE word: "
                            "physics, chemistry, biology, or chitchat."
                        ),
                    },
                    {"role": "user", "content": query},
                ],
            )
            route = resp.choices[0].message.content.strip().lower()
            if route in VALID_ROUTES:
                return route
        except Exception:
            pass

    return "chitchat"


def _missing_key_reply(route: str) -> str:
    return (
        "GROQ_API_KEY is not set in backend/.env yet. "
        "Add GROQ_API_KEY=your_key to backend/.env to enable live Groq AI responses. "
        "(Practice questions, mock tests, and attempt history work 100% offline without it.)"
    )


def ask_question_doubt(user_id: int, question_id: int, user_doubt: str) -> Dict[str, Any]:
    """Answer a doubt about a specific SQLite question using its verified text & official solution."""
    q = get_question_by_id(question_id)
    if not q:
        raise ValueError(f"Question {question_id} not found.")

    route = q["subject"] if q["subject"] in VALID_ROUTES else "chitchat"
    cache_key = hashlib.sha256(f"doubt:{question_id}:{user_doubt.strip().lower()}".encode()).hexdigest()
    cached = get_cached_ai(cache_key)
    if cached:
        save_chat_message(user_id, route, "user", user_doubt, question_id)
        save_chat_message(user_id, route, "assistant", cached, question_id)
        return {"route": route, "reply": cached, "cached": True}

    client = _get_groq_client()
    if not client:
        reply = _missing_key_reply(route)
        return {"route": route, "reply": reply, "cached": False}

    prompt = (
        f"Subject: {q['subject'].title()} | Chapter: {q['chapter_name']} | Year: {q['year']}\n"
        f"Question {q['question_num']}: {q['question_text']}\n"
        f"(1) {q['option_a']}\n(2) {q['option_b']}\n(3) {q['option_c']}\n(4) {q['option_d']}\n"
        f"Official Answer: ({q['correct_option']})\n"
        f"Book Explanation: {q['explanation']}\n\n"
        f"Student Doubt: {user_doubt}"
    )
    resp = client.chat.completions.create(
        model=GROQ_CHAT_MODEL,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an expert NEET {route.title()} tutor. Explain clearly and concisely "
                    "using the verified question and official answer provided."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    )
    reply = resp.choices[0].message.content.strip()
    set_cached_ai(cache_key, f"doubt:{route}", reply)
    save_chat_message(user_id, route, "user", user_doubt, question_id)
    save_chat_message(user_id, route, "assistant", reply, question_id)
    return {"route": route, "reply": reply, "cached": False}


def chat_with_tutor(user_id: int, message: str, question_id: Optional[int] = None) -> Dict[str, Any]:
    """Multi-turn 4-path routed LLM chat."""
    q = get_question_by_id(question_id) if question_id else None
    route = classify_route(message, q)

    client = _get_groq_client()
    if not client:
        reply = _missing_key_reply(route)
        save_chat_message(user_id, route, "user", message, question_id)
        save_chat_message(user_id, route, "assistant", reply, question_id)
        return {"route": route, "reply": reply}

    history = get_chat_history(user_id, limit=8)
    sys_msg = (
        f"You are practice24x7 AI, a friendly NEET UG {route} mentor. "
        if route != "chitchat"
        else "You are practice24x7 AI, a supportive NEET UG study coach for casual study chat and planning."
    )
    messages: List[Dict[str, str]] = [{"role": "system", "content": sys_msg}]
    for h in history:
        messages.append({"role": h["role"], "content": h["message_text"]})
    messages.append({"role": "user", "content": message})

    resp = client.chat.completions.create(model=GROQ_CHAT_MODEL, temperature=0.4, messages=messages)
    reply = resp.choices[0].message.content.strip()
    save_chat_message(user_id, route, "user", message, question_id)
    save_chat_message(user_id, route, "assistant", reply, question_id)
    return {"route": route, "reply": reply}


def generate_cheatsheet(chapter_id: int) -> Dict[str, Any]:
    """Generate a concise NEET revision cheat-sheet for a chapter."""
    cache_key = f"cheatsheet:{chapter_id}"
    cached = get_cached_ai(cache_key)
    if cached:
        return {"chapter_id": chapter_id, "cheatsheet": cached, "cached": True}

    with get_conn() as conn:
        ch = conn.execute("SELECT * FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
        if not ch:
            raise ValueError(f"Chapter {chapter_id} not found.")
        qs = conn.execute(
            "SELECT question_num, topic, question_text, explanation FROM questions WHERE chapter_id = ? LIMIT 30",
            (chapter_id,),
        ).fetchall()

    client = _get_groq_client()
    if not client:
        return {"chapter_id": chapter_id, "cheatsheet": _missing_key_reply(ch["subject"]), "cached": False}

    snippets = "\n".join(f"- Q{r['question_num']} ({r['topic']}): {r['question_text']}" for r in qs)
    resp = client.chat.completions.create(
        model=GROQ_CHAT_MODEL,
        temperature=0.3,
        messages=[
            {"role": "system", "content": "Create a crisp high-yield NEET revision cheat-sheet with key formulas & traps."},
            {"role": "user", "content": f"Chapter: {ch['chapter_name']} ({ch['subject']})\nSample PYQs:\n{snippets}"},
        ],
    )
    sheet = resp.choices[0].message.content.strip()
    set_cached_ai(cache_key, "cheatsheet", sheet)
    return {"chapter_id": chapter_id, "cheatsheet": sheet, "cached": False}


def transcribe_audio(audio_bytes: bytes, filename: str = "voice.webm") -> str:
    """Transcribe voice input using Groq's free-tier Whisper model."""
    client = _get_groq_client()
    if not client:
        raise RuntimeError("GROQ_API_KEY is not set in backend/.env.")
    transcription = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=GROQ_WHISPER_MODEL,
    )
    return transcription.text.strip()
