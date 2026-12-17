"""SQLite database layer for practice24x7."""

import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

from config import CHAPTER_CATALOG, DATA_DIR, DB_PATH


def get_conn() -> sqlite3.Connection:
    """Return a SQLite connection with row_factory enabled."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Create all tables and seed the 83-chapter catalog."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                class_level TEXT NOT NULL,
                chapter_num INTEGER NOT NULL,
                chapter_name TEXT NOT NULL,
                start_page TEXT NOT NULL,
                end_page TEXT NOT NULL,
                expected_questions INTEGER NOT NULL,
                UNIQUE(subject, class_level, chapter_num)
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chapter_id INTEGER NOT NULL REFERENCES chapters(id),
                subject TEXT NOT NULL,
                class_level TEXT NOT NULL,
                chapter_num INTEGER NOT NULL,
                chapter_name TEXT NOT NULL,
                topic TEXT DEFAULT '',
                year TEXT DEFAULT '',
                question_num INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_option INTEGER NOT NULL CHECK(correct_option BETWEEN 0 AND 4),
                explanation TEXT DEFAULT '',
                image_path TEXT DEFAULT '',
                source_page TEXT DEFAULT '',
                UNIQUE(chapter_id, question_num)
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                daily_goal INTEGER DEFAULT 30,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mock_tests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                subject_filter TEXT DEFAULT 'all',
                duration_sec INTEGER NOT NULL,
                total_score INTEGER DEFAULT 0,
                max_score INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                question_id INTEGER NOT NULL REFERENCES questions(id),
                selected_option INTEGER CHECK(selected_option IS NULL OR selected_option BETWEEN 1 AND 4),
                is_correct INTEGER NOT NULL DEFAULT 0,
                marks_awarded INTEGER NOT NULL DEFAULT 0,
                time_spent_sec INTEGER NOT NULL DEFAULT 0,
                mock_test_id INTEGER REFERENCES mock_tests(id),
                attempted_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                user_id INTEGER NOT NULL REFERENCES users(id),
                question_id INTEGER NOT NULL REFERENCES questions(id),
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, question_id)
            );

            CREATE TABLE IF NOT EXISTS ai_cache (
                cache_key TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                response_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                route TEXT NOT NULL,
                role TEXT NOT NULL,
                message_text TEXT NOT NULL,
                question_id INTEGER REFERENCES questions(id),
                created_at TEXT NOT NULL
            );
            """
        )

        for subject, items in CHAPTER_CATALOG.items():
            for class_lvl, ch_num, ch_name, start_p, end_p, expected_q in items:
                conn.execute(
                    """
                    INSERT INTO chapters (subject, class_level, chapter_num, chapter_name, start_page, end_page, expected_questions)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(subject, class_level, chapter_num) DO UPDATE SET
                        chapter_name = excluded.chapter_name,
                        start_page = excluded.start_page,
                        end_page = excluded.end_page,
                        expected_questions = excluded.expected_questions
                    """,
                    (subject, class_lvl, ch_num, ch_name, start_p, end_p, expected_q),
                )


def create_or_get_user(name: str, daily_goal: int = 30) -> Dict[str, Any]:
    """Create a user profile or return the existing one."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("User name cannot be empty.")
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE name = ?", (clean_name,)).fetchone()
        if row:
            return dict(row)
        now = datetime.utcnow().isoformat()
        cur = conn.execute(
            "INSERT INTO users (name, daily_goal, created_at) VALUES (?, ?, ?)",
            (clean_name, daily_goal, now),
        )
        return dict(conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


def list_users() -> List[Dict[str, Any]]:
    """List all user profiles."""
    with get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id").fetchall()]


def get_subjects_summary() -> List[Dict[str, Any]]:
    """Return chapter counts, expected questions, and ingested questions per subject."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.subject,
                   COUNT(c.id) AS total_chapters,
                   SUM(c.expected_questions) AS expected_questions,
                   COALESCE(SUM(qc.cnt), 0) AS ingested_questions
            FROM chapters c
            LEFT JOIN (
                SELECT chapter_id, COUNT(*) AS cnt FROM questions GROUP BY chapter_id
            ) qc ON qc.chapter_id = c.id
            GROUP BY c.subject
            ORDER BY c.subject
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_chapters(subject: str, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Return chapters for a subject with ingested counts and optional user accuracy."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*, COUNT(q.id) AS ingested_questions
            FROM chapters c
            LEFT JOIN questions q ON q.chapter_id = c.id
            WHERE c.subject = ?
            GROUP BY c.id
            ORDER BY CASE c.class_level WHEN 'XI' THEN 1 ELSE 2 END, c.chapter_num
            """,
            (subject.lower(),),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            if user_id is not None:
                stats = conn.execute(
                    """
                    SELECT COUNT(DISTINCT a.question_id) AS attempted,
                           SUM(CASE WHEN a.is_correct = 1 THEN 1 ELSE 0 END) AS correct_attempts,
                           COUNT(a.id) AS total_attempts
                    FROM attempts a
                    JOIN questions q ON q.id = a.question_id
                    WHERE a.user_id = ? AND q.chapter_id = ?
                    """,
                    (user_id, item["id"]),
                ).fetchone()
                item["attempted"] = stats["attempted"] or 0
                total_att = stats["total_attempts"] or 0
                corr = stats["correct_attempts"] or 0
                item["accuracy"] = round((corr / total_att) * 100, 1) if total_att else 0.0
            result.append(item)
        return result


def get_next_question(
    user_id: int, chapter_id: int, mode: str = "unattempted", offset: int = 0
) -> Optional[Dict[str, Any]]:
    """Fetch the next question in a chapter according to mode."""
    with get_conn() as conn:
        if mode == "unattempted":
            sql = """
                SELECT q.* FROM questions q
                WHERE q.chapter_id = ?
                  AND q.id NOT IN (SELECT question_id FROM attempts WHERE user_id = ?)
                ORDER BY q.question_num LIMIT 1 OFFSET ?
            """
            row = conn.execute(sql, (chapter_id, user_id, offset)).fetchone()
        elif mode == "wrong":
            sql = """
                SELECT q.* FROM questions q
                WHERE q.chapter_id = ?
                  AND q.id IN (
                      SELECT a.question_id FROM attempts a
                      WHERE a.user_id = ? AND a.is_correct = 0 AND a.selected_option IS NOT NULL
                  )
                ORDER BY q.question_num LIMIT 1 OFFSET ?
            """
            row = conn.execute(sql, (chapter_id, user_id, offset)).fetchone()
        elif mode == "bookmarked":
            sql = """
                SELECT q.* FROM questions q
                JOIN bookmarks b ON b.question_id = q.id
                WHERE q.chapter_id = ? AND b.user_id = ?
                ORDER BY q.question_num LIMIT 1 OFFSET ?
            """
            row = conn.execute(sql, (chapter_id, user_id, offset)).fetchone()
        else:
            sql = "SELECT * FROM questions WHERE chapter_id = ? ORDER BY question_num LIMIT 1 OFFSET ?"
            row = conn.execute(sql, (chapter_id, offset)).fetchone()
        return dict(row) if row else None


def get_question_by_id(question_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single question by ID."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        return dict(row) if row else None


def record_attempt(
    user_id: int,
    question_id: int,
    selected_option: Optional[int],
    time_spent_sec: int = 0,
    mock_test_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Grade an attempt (+4/-1/0), log it, and return the official answer & explanation."""
    with get_conn() as conn:
        q = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        if not q:
            raise ValueError(f"Question {question_id} not found.")
        correct = q["correct_option"]
        if selected_option is None:
            is_correct = 0
            marks = 0
        elif selected_option == correct:
            is_correct = 1
            marks = 4
        else:
            is_correct = 0
            marks = -1

        now = datetime.utcnow().isoformat()
        cur = conn.execute(
            """
            INSERT INTO attempts (user_id, question_id, selected_option, is_correct, marks_awarded, time_spent_sec, mock_test_id, attempted_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, question_id, selected_option, is_correct, marks, max(0, time_spent_sec), mock_test_id, now),
        )
        return {
            "attempt_id": cur.lastrowid,
            "question_id": question_id,
            "selected_option": selected_option,
            "correct_option": correct,
            "is_correct": bool(is_correct),
            "marks_awarded": marks,
            "explanation": q["explanation"],
        }


def get_attempt_history(
    user_id: int,
    subject: Optional[str] = None,
    chapter_id: Optional[int] = None,
    status: str = "all",
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Return chronological attempt history with optional filters."""
    clauses = ["a.user_id = ?"]
    params: List[Any] = [user_id]
    if subject:
        clauses.append("q.subject = ?")
        params.append(subject.lower())
    if chapter_id:
        clauses.append("q.chapter_id = ?")
        params.append(chapter_id)
    if status == "correct":
        clauses.append("a.is_correct = 1")
    elif status == "wrong":
        clauses.append("a.is_correct = 0 AND a.selected_option IS NOT NULL")
    elif status == "skipped":
        clauses.append("a.selected_option IS NULL")

    where_sql = " AND ".join(clauses)
    params.append(limit)
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT a.id AS attempt_id, a.selected_option, a.is_correct, a.marks_awarded,
                   a.time_spent_sec, a.attempted_at, a.mock_test_id,
                   q.id AS question_id, q.subject, q.class_level, q.chapter_num,
                   q.chapter_name, q.question_num, q.question_text, q.correct_option, q.year
            FROM attempts a
            JOIN questions q ON q.id = a.question_id
            WHERE {where_sql}
            ORDER BY a.id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]


def toggle_bookmark(user_id: int, question_id: int, note: str = "") -> bool:
    """Toggle a bookmark for a question. Returns True if now bookmarked, False if removed."""
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT 1 FROM bookmarks WHERE user_id = ? AND question_id = ?",
            (user_id, question_id),
        ).fetchone()
        if existing:
            conn.execute(
                "DELETE FROM bookmarks WHERE user_id = ? AND question_id = ?",
                (user_id, question_id),
            )
            return False
        conn.execute(
            "INSERT INTO bookmarks (user_id, question_id, note, created_at) VALUES (?, ?, ?, ?)",
            (user_id, question_id, note, datetime.utcnow().isoformat()),
        )
        return True


def create_mock_test(
    user_id: int,
    title: str,
    subject_filter: str = "all",
    num_questions: int = 20,
    duration_sec: int = 1200,
) -> Dict[str, Any]:
    """Create a timed mock test and select random ingested questions."""
    with get_conn() as conn:
        if subject_filter and subject_filter.lower() != "all":
            qs = conn.execute(
                "SELECT * FROM questions WHERE subject = ? ORDER BY RANDOM() LIMIT ?",
                (subject_filter.lower(), num_questions),
            ).fetchall()
        else:
            qs = conn.execute(
                "SELECT * FROM questions ORDER BY RANDOM() LIMIT ?",
                (num_questions,),
            ).fetchall()
        max_score = len(qs) * 4
        now = datetime.utcnow().isoformat()
        cur = conn.execute(
            """
            INSERT INTO mock_tests (user_id, title, subject_filter, duration_sec, total_score, max_score, created_at)
            VALUES (?, ?, ?, ?, 0, ?, ?)
            """,
            (user_id, title, subject_filter, duration_sec, max_score, now),
        )
        return {
            "mock_test_id": cur.lastrowid,
            "title": title,
            "duration_sec": duration_sec,
            "max_score": max_score,
            "questions": [dict(r) for r in qs],
        }


def finish_mock_test(mock_test_id: int) -> Dict[str, Any]:
    """Compute and persist total_score for a mock test."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(marks_awarded), 0) AS score,
                   COUNT(id) AS attempted,
                   SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct
            FROM attempts WHERE mock_test_id = ?
            """,
            (mock_test_id,),
        ).fetchone()
        score = row["score"] or 0
        conn.execute("UPDATE mock_tests SET total_score = ? WHERE id = ?", (score, mock_test_id))
        mt = dict(conn.execute("SELECT * FROM mock_tests WHERE id = ?", (mock_test_id,)).fetchone())
        mt["attempted"] = row["attempted"] or 0
        mt["correct"] = row["correct"] or 0
        return mt


def get_weak_chapters(user_id: int) -> List[Dict[str, Any]]:
    """Return chapters with <60% accuracy or >90s average solve time."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT q.chapter_id, q.subject, q.class_level, q.chapter_num, q.chapter_name,
                   COUNT(a.id) AS attempts,
                   ROUND(AVG(a.is_correct) * 100, 1) AS accuracy_pct,
                   ROUND(AVG(a.time_spent_sec), 1) AS avg_time_sec
            FROM attempts a
            JOIN questions q ON q.id = a.question_id
            WHERE a.user_id = ?
            GROUP BY q.chapter_id
            HAVING accuracy_pct < 60.0 OR avg_time_sec > 90.0
            ORDER BY accuracy_pct ASC, avg_time_sec DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_progress_summary(user_id: int) -> Dict[str, Any]:
    """Return overall progress summary and today's goal status for a user."""
    today_prefix = datetime.utcnow().strftime("%Y-%m-%d")
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise ValueError(f"User {user_id} not found.")
        totals = conn.execute(
            """
            SELECT COUNT(id) AS total_attempts,
                   COALESCE(SUM(is_correct), 0) AS total_correct,
                   COALESCE(SUM(marks_awarded), 0) AS total_marks,
                   COALESCE(AVG(time_spent_sec), 0) AS avg_time_sec
            FROM attempts WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
        today = conn.execute(
            "SELECT COUNT(id) AS cnt FROM attempts WHERE user_id = ? AND attempted_at LIKE ?",
            (user_id, f"{today_prefix}%"),
        ).fetchone()
        total_att = totals["total_attempts"] or 0
        total_corr = totals["total_correct"] or 0
        return {
            "user": dict(user),
            "total_attempts": total_att,
            "total_correct": total_corr,
            "accuracy_pct": round((total_corr / total_att) * 100, 1) if total_att else 0.0,
            "total_marks": totals["total_marks"],
            "avg_time_sec": round(totals["avg_time_sec"] or 0.0, 1),
            "today_attempts": today["cnt"] or 0,
            "daily_goal": user["daily_goal"],
        }


def get_leaderboard() -> List[Dict[str, Any]]:
    """Return multi-friend leaderboard ordered by total NEET marks."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.name,
                   COUNT(a.id) AS total_attempts,
                   COALESCE(SUM(a.is_correct), 0) AS total_correct,
                   COALESCE(SUM(a.marks_awarded), 0) AS total_marks
            FROM users u
            LEFT JOIN attempts a ON a.user_id = u.id
            GROUP BY u.id
            ORDER BY total_marks DESC, total_correct DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_owner_overview(recent_limit: int = 25) -> Dict[str, Any]:
    """Return owner-level visibility of every user's progress, activity status, and recent feed."""
    today_prefix = datetime.utcnow().strftime("%Y-%m-%d")
    with get_conn() as conn:
        user_rows = conn.execute(
            """
            SELECT u.id, u.name, u.daily_goal, u.created_at,
                   COUNT(a.id) AS total_attempts,
                   COALESCE(SUM(a.is_correct), 0) AS total_correct,
                   COALESCE(SUM(a.marks_awarded), 0) AS total_marks,
                   COALESCE(AVG(a.time_spent_sec), 0) AS avg_time_sec,
                   SUM(CASE WHEN a.attempted_at LIKE ? THEN 1 ELSE 0 END) AS today_attempts,
                   MAX(a.attempted_at) AS last_active_at,
                   (SELECT COUNT(*) FROM mock_tests m WHERE m.user_id = u.id) AS mock_tests_count
            FROM users u
            LEFT JOIN attempts a ON a.user_id = u.id
            GROUP BY u.id
            ORDER BY today_attempts DESC, total_marks DESC, u.id ASC
            """,
            (f"{today_prefix}%",),
        ).fetchall()

        users_summary = []
        for r in user_rows:
            item = dict(r)
            att = item["total_attempts"] or 0
            corr = item["total_correct"] or 0
            today_att = item["today_attempts"] or 0
            item["today_attempts"] = today_att
            item["accuracy_pct"] = round((corr / att) * 100, 1) if att else 0.0
            item["avg_time_sec"] = round(item["avg_time_sec"] or 0.0, 1)
            item["goal_pct"] = round(min(100.0, (today_att / max(1, item["daily_goal"])) * 100), 1)
            if today_att > 0:
                item["status"] = "Active Today"
            elif att > 0:
                item["status"] = "Idle"
            else:
                item["status"] = "Not Started"
            users_summary.append(item)

        recent_rows = conn.execute(
            """
            SELECT u.name AS user_name, q.subject, q.chapter_name, q.question_num,
                   a.selected_option, a.is_correct, a.marks_awarded, a.time_spent_sec, a.attempted_at
            FROM attempts a
            JOIN users u ON u.id = a.user_id
            JOIN questions q ON q.id = a.question_id
            ORDER BY a.id DESC
            LIMIT ?
            """,
            (recent_limit,),
        ).fetchall()

        return {
            "total_users": len(users_summary),
            "active_today_count": sum(1 for u in users_summary if u["status"] == "Active Today"),
            "users": users_summary,
            "recent_activity": [dict(r) for r in recent_rows],
        }


def get_cached_ai(cache_key: str) -> Optional[str]:
    """Retrieve cached AI response if present."""
    with get_conn() as conn:
        row = conn.execute("SELECT response_text FROM ai_cache WHERE cache_key = ?", (cache_key,)).fetchone()
        return row["response_text"] if row else None


def set_cached_ai(cache_key: str, mode: str, response_text: str) -> None:
    """Cache an AI response."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO ai_cache (cache_key, mode, response_text, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET response_text = excluded.response_text, created_at = excluded.created_at
            """,
            (cache_key, mode, response_text, datetime.utcnow().isoformat()),
        )


def save_chat_message(
    user_id: int, route: str, role: str, message_text: str, question_id: Optional[int] = None
) -> None:
    """Persist a multi-turn AI chat message."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO chat_messages (user_id, route, role, message_text, question_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, route, role, message_text, question_id, datetime.utcnow().isoformat()),
        )


def get_chat_history(user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    """Fetch recent chat messages for a user (oldest first)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, route, role, message_text, question_id, created_at
            FROM chat_messages
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
