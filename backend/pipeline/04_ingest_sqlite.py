"""Step 4: Ingest verified chapter JSONs into SQLite (pyq_tracker.db)."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import EXTRACTED_DIR
from pipeline.verify_lib import verify_or_raise
from tracker_db import get_conn, init_db


def ingest_file(json_path: Path, skip_verify: bool = False) -> int:
    """Ingest a single extracted chapter JSON into SQLite."""
    if not skip_verify:
        verify_or_raise(json_path)

    data = json.loads(json_path.read_text(encoding="utf-8"))
    subject = data["subject"].lower()
    class_level = data["class_level"].upper()
    chapter_num = int(data["chapter_num"])
    chapter_name = data["chapter_name"]

    init_db()
    inserted = 0
    with get_conn() as conn:
        ch = conn.execute(
            "SELECT id FROM chapters WHERE subject = ? AND class_level = ? AND chapter_num = ?",
            (subject, class_level, chapter_num),
        ).fetchone()
        if not ch:
            raise ValueError(f"Chapter not found in DB: {subject} {class_level} Ch {chapter_num}")
        chapter_id = ch["id"]

        for q in data["questions"]:
            conn.execute(
                """
                INSERT INTO questions (
                    chapter_id, subject, class_level, chapter_num, chapter_name,
                    topic, year, question_num, question_text,
                    option_a, option_b, option_c, option_d,
                    correct_option, explanation, image_path, source_page
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(chapter_id, question_num) DO UPDATE SET
                    topic = excluded.topic,
                    year = excluded.year,
                    question_text = excluded.question_text,
                    option_a = excluded.option_a,
                    option_b = excluded.option_b,
                    option_c = excluded.option_c,
                    option_d = excluded.option_d,
                    correct_option = excluded.correct_option,
                    explanation = excluded.explanation,
                    image_path = excluded.image_path,
                    source_page = excluded.source_page
                """,
                (
                    chapter_id,
                    subject,
                    class_level,
                    chapter_num,
                    chapter_name,
                    q.get("topic", ""),
                    q.get("year", ""),
                    int(q["question_num"]),
                    q["question_text"],
                    q["option_a"],
                    q["option_b"],
                    q["option_c"],
                    q["option_d"],
                    int(q["correct_option"]),
                    q.get("explanation", ""),
                    q.get("image_path", ""),
                    q.get("source_page", ""),
                ),
            )
            inserted += 1

    print(f"Ingested {inserted} questions from {json_path.name} into pyq_tracker.db")
    return inserted


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Ingest a specific JSON file")
    parser.add_argument("--skip-verify", action="store_true", help="Skip strict verification")
    args = parser.parse_args()

    files = [Path(args.file)] if args.file else sorted(EXTRACTED_DIR.rglob("*.json"))
    if not files:
        print("No extracted JSON files found.")
        sys.exit(1)

    total = 0
    for f in files:
        total += ingest_file(f, skip_verify=args.skip_verify)
    print(f"Total questions ingested: {total}")
