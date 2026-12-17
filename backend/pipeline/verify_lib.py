"""Shared verification helpers for extracted chapter JSONs."""

import json
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHAPTER_CATALOG


def verify_chapter_file(json_path: Path) -> List[str]:
    """Return a list of validation errors (empty list = 100% verified)."""
    errors: List[str] = []
    data = json.loads(json_path.read_text(encoding="utf-8"))
    subject = data["subject"]
    class_level = data["class_level"]
    chapter_num = data["chapter_num"]
    questions = data.get("questions", [])

    ch_info = next(
        (c for c in CHAPTER_CATALOG[subject] if c[0] == class_level and c[1] == chapter_num),
        None,
    )
    if not ch_info:
        return [f"Unknown chapter {subject} {class_level} Ch {chapter_num}"]

    expected = ch_info[5]
    if len(questions) != expected:
        errors.append(f"Count mismatch: got {len(questions)}, expected {expected}")

    nums = [q.get("question_num") for q in questions]
    if nums != list(range(1, expected + 1)):
        errors.append("Question numbering is not contiguous 1..N")

    for q in questions:
        qnum = q.get("question_num")
        if not q.get("question_text", "").strip():
            errors.append(f"Q{qnum}: empty question_text")
        for opt in ("option_a", "option_b", "option_c", "option_d"):
            if not q.get(opt, "").strip():
                errors.append(f"Q{qnum}: empty {opt}")
        if q.get("correct_option") not in (1, 2, 3, 4):
            errors.append(f"Q{qnum}: invalid correct_option={q.get('correct_option')}")

    return errors


def verify_or_raise(json_path: Path) -> None:
    """Raise ValueError if chapter verification fails."""
    errs = verify_chapter_file(json_path)
    if errs:
        raise ValueError(f"Verification failed for {json_path.name}: " + "; ".join(errs[:5]))
