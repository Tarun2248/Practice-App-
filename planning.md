# `practice24x7` — Complete NEET PYQ Practice App Plan (JSON-First Architecture)

## 1. Project Overview
A **NEETPrep-style Previous Year Questions (PYQ) practice application** (`practice24x7`) for NEET aspirants, built on a **100% free-of-cost, zero-hallucination architecture** with a **strictly separated Backend and Frontend**.

### Core Principle: Deterministic Practice vs. Optional GenAI
- **Practice & Mock Tests (100% SQLite, Zero LLM/RAG):** Every question, option, diagram, answer key, and official book explanation is served directly from a verified SQLite database (`pyq_tracker.db`). No LLM or vector search is ever used to fetch, generate, or grade MCQs.
- **GenAI & Minimal RAG (Groq Free Tier):** Used **only** for:
  1. **Context-First "Ask AI About This Question"** — passes the exact SQLite question, options, and official solution straight to Groq (no fragile PDF retrieval).
  2. **Study Chit-Chat** — general NEET concept clarification and study help via Groq.
  3. **Optional "Find Similar PYQs"** — local embeddings (`all-MiniLM-L6-v2` + ChromaDB) built from the *already-clean SQLite text* (zero API calls).

### Verified Source Dataset Inventory (7,272 Questions / 83 Chapters)
The 3 Polotno canvas JSON files in `d:\Neet_pyq_project\` contain **544 scanned book-page photos** (base64 JPEGs, no embedded text) from *Disha Errorless 39 Years NTA NEET UG (2026–1988)*:

| Subject | Source File | JSON Pages | Chapters | Verified Questions |
|---|---|---:|---:|---:|
| **Biology** | `KOHINOORBIOPYQ39NEET (1).json` (385.5 MB) | 237 | 32 (19 XI + 13 XII) | **3,709** (1,959 XI + 1,750 XII) |
| **Chemistry** | `CHEMISTRY 39 YEARS PYQs BY TEAM KOHINOOR .json` (175.1 MB) | 136 | 22 (10 XI + 12 XII) | **1,686** (808 XI + 878 XII) |
| **Physics** | `PHYSICS 39 PYQ BY TEAM KOHINOOR #TeamKohinoor .json` (222.4 MB) | 171 | 29 (14 XI + 15 XII) | **1,877** (884 XI + 993 XII) |
| **Total** | **3 Raw JSONs (~783 MB)** | **544** | **83** | **7,272** |

> **Runtime Rule:** The 3 raw JSON files (~783 MB) are **never** loaded at runtime. An offline pipeline extracts them once into clean per-chapter JSONs, cropped diagram images, and `backend/data/pyq_tracker.db`.

---

## 2. Part 1: Backend Plan (Build & Verify First)

### Backend Folder Structure
```text
backend/
├── .env                        # GROQ_API_KEY and model config
├── requirements.txt            # Python dependencies
├── config.py                   # Paths, expected chapter counts, Groq & local models
├── pipeline/
│   ├── 01_split_pages.py       # Decode base64 JPEGs, auto-rotate, split 2-page spreads
│   ├── 02_extract_chapters.py  # Vision/structured extraction -> per-chapter JSON + diagram crops
│   ├── 03_verify_chapters.py   # Cross-check Answer Keys, Solutions & exact 7,272 counts
│   └── 04_ingest_sqlite.py     # Load verified per-chapter JSONs into pyq_tracker.db
├── tracker_db.py               # SQLite schema & CRUD (questions, users, attempts, mocks, cache)
├── ai_tutor.py                 # Context-first Groq doubt solver, chit-chat & optional Similar PYQs
├── cli_app.py                  # Terminal test harness to verify practice, mocks & AI before API
├── server.py                   # FastAPI server (REST API + /images static + serves frontend/)
└── data/
    ├── pages/                  # Intermediate split single-page JPEGs (offline only)
    ├── extracted/              # Clean verified per-chapter JSONs (83 files)
    ├── images/                 # Cropped question/diagram PNGs served via /images/...
    ├── pyq_tracker.db          # Runtime SQLite DB (chapters, 7,272 questions, user tracking)
    └── chroma_db/              # Optional local vector store (built from clean SQLite text)
```

---

### Stage A: Offline Data Extraction & Verification Pipeline

#### Step 1 — Decode, Auto-Orient & Split (`01_split_pages.py`)
- Streams each of the 3 Polotno JSONs page-by-page (low memory).
- Decodes `src` base64 JPEGs, auto-rotates 90°-rotated landscape scans, and splits 2-page spreads into individual book pages (`A-1..A-*`, `B-1..B-*`).
- Maps every book page to its exact chapter using the verified Table of Contents ranges and outputs 83 chapter folders under `backend/data/pages/<subject>/<class>_ch<num>/`.

#### Step 2 — Hybrid Structured Extraction + Diagram Cropping (`02_extract_chapters.py`)
- Processes **one chapter at a time** into `backend/data/extracted/<subject>/<class>_ch<num>.json`.
- Extracts each question as structured JSON:
  - `question_num`, `topic`, `year`, `question_text` (with LaTeX `$...$`), `option_a`, `option_b`, `option_c`, `option_d`, `correct_option` (`1–4`), `explanation` (from *Hints & Solutions*), `source_page`.
- **Zero Diagram Distortion:** Any question containing a circuit, ray diagram, graph, biological figure, or organic reaction scheme has its figure cropped cleanly into `backend/data/images/<subject>/<class>_ch<num>/q_<num>.png` and linked via `image_path`.
- **Pilot First:** Run and inspect **1 pilot chapter** (e.g., Physics Ch 1 or Biology Ch 1) before batch-processing all 83 chapters.

#### Step 3 — 100% Automated Verification (`03_verify_chapters.py`)
Before anything enters SQLite, every chapter JSON must pass 3 automated checks:
1. **Exact Count Assertion:** Extracted question count must match the verified book count for that chapter (summing to **3,709 + 1,686 + 1,877 = 7,272**).
2. **Sequence Integrity:** Question numbers `1..N` are contiguous with no gaps or duplicates.
3. **Answer-Key Cross-Check:** `correct_option` matches both the chapter's printed **Answer Key table** and the answer number `(1)–(4)` at the start of its **Hints & Solutions** entry.

#### Step 4 — SQLite Ingestion (`04_ingest_sqlite.py`)
- Loads all 83 verified chapter JSONs into `backend/data/pyq_tracker.db` idempotently.

---

### Stage B: SQLite Relational Schema (`tracker_db.py`)
- `chapters`: `id, subject, class_level, chapter_num, chapter_name, page_range, expected_questions`
- `questions`: `id, chapter_id, subject, class_level, chapter_num, chapter_name, topic, year, question_num, question_text, option_a, option_b, option_c, option_d, correct_option, explanation, image_path, source_page`
- `users`: `id, name, daily_goal, created_at`
- `attempts`: `id, user_id, question_id, selected_option, is_correct, marks_awarded (+4/-1/0), time_spent_sec, mock_test_id, attempted_at`
- `mock_tests`: `id, user_id, title, subject_filter, duration_sec, total_score, max_score, created_at`
- `bookmarks`: `user_id, question_id, note, created_at`
- `ai_cache`: `cache_key, mode, response_text, created_at`
- `chat_messages`: `id, user_id, route (physics|chemistry|biology|chitchat), role (user|assistant), message_text, question_id (nullable), created_at`

#### Core Database & Practice Operations
- `get_chapters(subject, user_id)` → returns chapters with `total_questions`, `attempted`, `correct`, `accuracy`.
- `get_next_question(user_id, chapter_id, mode)` → supports `unattempted | wrong | bookmarked | all` with deterministic ordering or shuffle.
- `record_attempt(user_id, question_id, selected_option, time_spent_sec, mock_test_id)` → grades deterministically (`+4` correct, `-1` wrong, `0` skipped), logs the attempt, and returns `correct_option` + `explanation`.
- `get_attempt_history(user_id, subject, chapter_id, status)` → full chronological attempt log (`selected_option`, `correct_option`, `marks_awarded`, `time_spent_sec`, `attempted_at`), filterable by `all | correct | wrong | skipped` to power the **Attempt History** & **Mistake Notebook**.
- `create_mock_test(...)` & `submit_mock_test(...)` → builds timed custom tests across selected subjects/chapters.
- `get_weak_chapters(user_id)` → flags chapters with `< 60%` accuracy or `> 90s` average solve time.
- `get_progress_summary(user_id)` & `get_leaderboard()` → daily goals, streaks, and multi-friend rankings.

---

### Stage C: 4-Path Router, LLM Chat & Free Voice (`ai_tutor.py`)
- **4-Path Intent Router (Groq):** Classifies every user chat/doubt message into one of 4 explicit paths and returns the active `route` badge to the UI:
  1. `physics` → Physics context (active SQLite question or Physics ChromaDB collection) + Groq LLM
  2. `chemistry` → Chemistry context (active SQLite question or Chemistry ChromaDB collection) + Groq LLM
  3. `biology` → Biology context (active SQLite question or Biology ChromaDB collection) + Groq LLM
  4. `chitchat` → General NEET mentoring, study planning, or casual conversation via Groq LLM
- **Multi-Turn LLM Chat:** Maintains per-user conversation memory (`chat_messages` table) so users can chat naturally with the AI tutor or ask follow-ups on any question.
- **Mode 1 — Question Doubt Solver (Context-First):** When triggered from a question, passes the exact SQLite `question_text`, `option_a..d`, `correct_option`, and official `explanation` straight to Groq (cached in `ai_cache`).
- **Mode 2 — Chapter Cheat-Sheet / Formula Extractor:** Summarizes key formulas/concepts for a chapter from its SQLite questions/solutions via Groq (cached in `ai_cache`).
- **Mode 3 — Optional Similar PYQs (Zero API Calls):** Embeds clean SQLite question texts locally with `sentence-transformers/all-MiniLM-L6-v2` into `backend/data/chroma_db/` (3 collections: `physics`, `chemistry`, `biology`) to return top-$k$ related PYQs.
- **100% Free Voice Chat Architecture (Zero Paid APIs):**
  - **Primary (Browser-Native, Zero Backend Cost):** Uses the browser's free **Web Speech API** (`SpeechRecognition` for mic → text, and `window.speechSynthesis` for speaking the LLM's reply aloud).
  - **Optional Free Fallback (Groq Whisper):** `POST /ai/voice-transcribe` using Groq's free-tier `whisper-large-v3-turbo` if a user's browser lacks `SpeechRecognition`, paired with browser `speechSynthesis` (or free `edge-tts`).

---

### Stage D: Terminal Test Harness & FastAPI Server

#### Terminal Verification (`cli_app.py`)
- Tests the entire backend end-to-end in the terminal before touching the UI:
  - Profile selection → Subject → Chapter → 1-by-1 practice (`1/2/3/4`, `S` skip, `B` bookmark, `AI <doubt>`) → Mock Test → Attempt History, Mistake Notebook & Leaderboard → 4-Path AI Chat.

#### FastAPI REST Endpoints (`server.py`)
- **Health & Profiles:** `GET /health`, `GET /users`, `POST /users`
- **Catalog:** `GET /subjects`, `GET /chapters?subject=...&user_id=...`
- **Practice:** `GET /pyq/counts`, `GET /pyq/next`, `POST /pyq/submit`, `POST /pyq/bookmark`, `GET /pyq/{id}/similar`
- **Mock Tests:** `POST /mock-test/create`, `POST /mock-test/{id}/finish`
- **Analytics & History:** `GET /tracker/summary`, `GET /tracker/history`, `GET /tracker/weak-chapters`, `GET /tracker/leaderboard`
- **4-Path AI Chat & Free Voice:** `POST /ai/ask`, `POST /ai/chat`, `GET /ai/chat/history`, `POST /ai/cheatsheet`, `POST /ai/voice-transcribe`
- **Static Assets:** Serves `backend/data/images/` at `/images/...` and `frontend/` at `/`.

---

## 3. Part 2: Frontend Plan (After Backend Is Verified)

### Brand & Visual System (`practice24x7` — Cyber Sage & Champagne Gold PWA)
- **Zero-Build Stack:** `frontend/index.html`, `app.js`, `styles.css`, `manifest.json` (Tailwind CSS CDN + **KaTeX** for LaTeX math), served directly by FastAPI.
- **Dark Mode:** Background `#0D1117`, Cards `#161B22`, Primary `#F59E0B` (Champagne Gold), Secondary `#10B981` (Sage).
- **Light Mode:** Background `#F7F6F2`, Cards `#FFFFFF`, Primary `#B45309`, Secondary `#059669`.
- **Subject Badges:** Physics `#0284C7` · Chemistry `#D97706` · Biology `#059669`.

### Core Frontend Views
1. **Practice View:** Subject cards → Chapter list (showing exact verified counts & accuracy) → 1-by-1 Question Card with KaTeX math, native diagram rendering (`image_path`), per-question stopwatch, Question Palette, Bookmark, official *Hints & Solutions*, **Ask AI About This Question**, and **Find Similar PYQs**.
2. **Custom Timed Mock Test:** Subject/chapter filter, question count, countdown timer, palette, and `+4 / -1 / 0` scorecard.
3. **Attempt History, Mistake Notebook & Leaderboard:** Full chronological history of every attempted question (with filters for Subject, Chapter, Correct/Wrong/Skipped, time spent, and 1-click retry), Weak-Chapter Detector, Daily Goal tracker, and Friend Leaderboard.
4. **4-Path AI Chat & Free Voice Assistant:** Multi-turn Groq chat with live **Route Indicator Badge** (`physics` · `chemistry` · `biology` · `chitchat`), **Mic Button** (free Web Speech API / Groq Whisper fallback), and **Auto-Speak Toggle** (`speechSynthesis`).

---

## 4. Execution Order (Milestones)
1. **Milestone 1 — Pipeline Pilot:** Build `01_split_pages.py`, `02_extract_chapters.py`, and `03_verify_chapters.py`; run on **1 pilot chapter** and verify 100% accuracy.
2. **Milestone 2 — Full Dataset Ingestion:** Process all **83 chapters**, pass `03_verify_chapters.py` (**7,272 / 7,272**), and populate `pyq_tracker.db`.
3. **Milestone 3 — Core Backend & CLI:** Build `tracker_db.py`, `ai_tutor.py`, and `cli_app.py`; test practice, mock scoring, and Groq doubt solving in terminal.
4. **Milestone 4 — FastAPI Server:** Build `server.py` and verify all REST endpoints + `/images/` serving.
5. **Milestone 5 — Frontend PWA:** Build `frontend/` views connected to FastAPI.
