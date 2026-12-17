"""Step 2B: Deterministic Python parser for 2-column NEET PYQ OCR text -> structured JSON."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHAPTER_CATALOG, DATA_DIR, EXTRACTED_DIR

OCR_DIR = DATA_DIR / "ocr"

OPT_RE = re.compile(r"^\s*\(([1-4])\)\s*(.*)$")
OPT_UNICODE_RE = re.compile(r"^\s*\(?([1-4])[)）]\s*(.*)$")
Q_START_RE = re.compile(r"^\s*(\d{1,3})\.\s*(.*)$")
SOL_START_RE = re.compile(r"^\s*(\d{1,3})\.\s*\(([1-4])\)\s*(.*)$")
SOL_BARE_ANS_RE = re.compile(r"^\s*\(([1-4])\)\s*(.*)$")
YEAR_RE = re.compile(r"\b(19\d{2}|20[0-2]\d)\b")
TOPIC_RE = re.compile(r"^(Topic-[^\n]+)$", re.IGNORECASE)


def split_inline_options(line: str) -> List[str]:
    """Split lines that contain multiple inline options like '(1) foo (2) bar'."""
    parts = re.split(r"(?=(?:^|\s)\([1-4]\)\s*)", line)
    return [p.strip() for p in parts if p.strip()]


def normalize_line(line: str) -> str:
    s = line.replace("）", ")").replace("（", "(").strip()
    s = re.sub(r"^\(([lI|])\)\s*", "(1) ", s)
    s = re.sub(r"\s\(([lI|])\)\s*", " (1) ", s)
    return s


def split_sections(text: str) -> Tuple[List[str], List[str]]:
    """Split chapter OCR text into question lines and hints/solutions lines."""
    lines = [normalize_line(l) for l in text.splitlines()]
    q_lines: List[str] = []
    s_lines: List[str] = []
    in_solutions = False
    skip_quiz = False

    for line in lines:
        if not line:
            continue
        if re.search(r"\bHints\s*&?\s*Solutions?\b", line, re.IGNORECASE):
            in_solutions = True
            skip_quiz = False
            continue
        if "Mini Quiz" in line or "Quiz-1" in line or "Quiz-2" in line or "Quiz-3" in line:
            skip_quiz = True
            continue
        if "=== PAGE " in line:
            skip_quiz = False
        if skip_quiz:
            continue
        if in_solutions:
            s_lines.append(line)
        else:
            q_lines.append(line)
    return q_lines, s_lines


def parse_questions(q_lines: List[str], expected_q: int = 300) -> Dict[int, Dict[str, Any]]:
    """Parse numbered MCQs and (1)-(4) options deterministically."""
    questions: Dict[int, Dict[str, Any]] = {}
    current_page = ""
    current_topic = ""
    in_trend_header = True
    cur_q: Dict[str, Any] = {}
    cur_opt = 0
    next_expected_num = 1

    def flush_q() -> None:
        nonlocal cur_q, cur_opt, next_expected_num
        if cur_q and cur_q.get("question_text"):
            qnum = cur_q["question_num"]
            questions[qnum] = cur_q
            next_expected_num = qnum + 1
        cur_q = {}
        cur_opt = 0

    for raw_line in q_lines:
        for line in split_inline_options(raw_line):
            if line.startswith("=== PAGE "):
                current_page = line.replace("=== PAGE ", "").replace(" ===", "").strip()
                continue
            if line == "--- RIGHT COLUMN ---":
                continue
            if "ANSWER KEY" in line.upper():
                flush_q()
                return questions
            if re.match(r"^(Topic|To\s*ic)\b", line, re.IGNORECASE):
                in_trend_header = False
                current_topic = line
                continue
            if in_trend_header:
                if re.match(r"^1\.\s*", line):
                    in_trend_header = False
                else:
                    continue

            # Check option line (1)..(4)
            m_opt = OPT_UNICODE_RE.match(line)
            if m_opt and cur_q:
                opt_idx = int(m_opt.group(1))
                opt_text = m_opt.group(2).strip()
                key = ("option_a", "option_b", "option_c", "option_d")[opt_idx - 1]
                cur_opt = opt_idx
                cur_q[key] = (cur_q.get(key, "") + " " + opt_text).strip()
                continue

            # Check explicit question number "N. ..."
            m_q = Q_START_RE.match(line)
            if m_q:
                cand = int(m_q.group(1))
                is_seq = cur_q and cand == cur_q["question_num"] + 1
                if 1 <= cand <= expected_q and (cur_opt == 4 or not cur_q or is_seq):
                    flush_q()
                    cur_q = {
                        "question_num": cand,
                        "topic": current_topic,
                        "year": "",
                        "question_text": m_q.group(2).strip(),
                        "option_a": "",
                        "option_b": "",
                        "option_c": "",
                        "option_d": "",
                        "correct_option": 0,
                        "explanation": "",
                        "source_page": current_page,
                    }
                    continue

            # If we finished option 4 and a new stem starts without a visible number, infer sequential qnum
            if cur_opt == 4 and cur_q.get("option_d") and not YEAR_RE.fullmatch(line):
                flush_q()
                cur_q = {
                    "question_num": next_expected_num,
                    "topic": current_topic,
                    "year": "",
                    "question_text": line,
                    "option_a": "",
                    "option_b": "",
                    "option_c": "",
                    "option_d": "",
                    "correct_option": 0,
                    "explanation": "",
                    "source_page": current_page,
                }
                continue

            if cur_q:
                ym = YEAR_RE.search(line)
                if ym and not cur_q["year"]:
                    cur_q["year"] = ym.group(1)
                if cur_opt == 0:
                    cur_q["question_text"] = (cur_q["question_text"] + " " + line).strip()
                else:
                    key = ("option_a", "option_b", "option_c", "option_d")[cur_opt - 1]
                    cur_q[key] = (cur_q[key] + " " + line).strip()

    flush_q()
    return questions


def parse_solutions(s_lines: List[str], expected_q: int = 300) -> Dict[int, Tuple[int, str]]:
    """Parse Hints & Solutions entries: N. (ans) explanation or bare (ans) when N. was dropped."""
    sols: Dict[int, Tuple[int, str]] = {}
    cur_num = 0
    cur_ans = 0
    next_sol = 1
    cur_exp: List[str] = []

    def flush_s() -> None:
        nonlocal next_sol
        if 1 <= cur_num <= expected_q and cur_ans in (1, 2, 3, 4):
            sols[cur_num] = (cur_ans, " ".join(cur_exp).strip())
            next_sol = cur_num + 1

    for line in s_lines:
        if line.startswith("=== PAGE ") or line == "--- RIGHT COLUMN ---":
            continue
        m = SOL_START_RE.match(line)
        if m and 1 <= int(m.group(1)) <= expected_q:
            flush_s()
            cur_num = int(m.group(1))
            cur_ans = int(m.group(2))
            cur_exp = [m.group(3).strip()] if m.group(3).strip() else []
            continue
        m_bare = SOL_BARE_ANS_RE.match(line)
        if m_bare and (not cur_num or len(cur_exp) >= 1 or cur_ans):
            flush_s()
            cur_num = next_sol
            cur_ans = int(m_bare.group(1))
            cur_exp = [m_bare.group(2).strip()] if m_bare.group(2).strip() else []
            continue
        if cur_num:
            cur_exp.append(line)
    flush_s()
    return sols


def parse_answer_key_block(lines: List[str]) -> Dict[int, int]:
    """Extract (qnum, answer) pairs from Answer Key tables."""
    keys: Dict[int, int] = {}
    in_ak = False
    for line in lines:
        if "ANSWER KEY" in line.upper():
            in_ak = True
            continue
        if in_ak:
            if "MINI QUIZ" in line.upper() or "HINTS" in line.upper() or line.startswith("=== PAGE "):
                in_ak = False
                continue
            for m in re.finditer(r"\b(\d{1,3})\s*\(([1-4])\)", line):
                keys[int(m.group(1))] = int(m.group(2))
    return keys


def parse_chapter_ocr(subject: str, class_level: str, chapter_num: int) -> Path:
    """Parse a chapter OCR .txt file into extracted JSON."""
    ocr_file = OCR_DIR / subject / f"{class_level}_ch{chapter_num:02d}.txt"
    if not ocr_file.exists():
        raise FileNotFoundError(f"OCR file not found: {ocr_file}")

    ch_info = next(c for c in CHAPTER_CATALOG[subject] if c[0] == class_level and c[1] == chapter_num)
    _, _, ch_name, _, _, expected_q = ch_info

    text = ocr_file.read_text(encoding="utf-8")
    all_norm = [normalize_line(l) for l in text.splitlines() if l.strip()]
    ak_map = parse_answer_key_block(all_norm)
    q_lines, s_lines = split_sections(text)
    questions = parse_questions(q_lines, expected_q=expected_q)
    # Also scan all lines for explicit "N. (ans)" if Hints header was missed by OCR
    solutions = parse_solutions(s_lines if s_lines else all_norm, expected_q=expected_q)
    for line in all_norm:
        m = SOL_START_RE.match(line)
        if m:
            qn = int(m.group(1))
            if 1 <= qn <= expected_q and qn not in solutions:
                solutions[qn] = (int(m.group(2)), m.group(3).strip())

    for qnum, ans_val in ak_map.items():
        if qnum in questions and questions[qnum].get("correct_option", 0) not in (1, 2, 3, 4):
            questions[qnum]["correct_option"] = ans_val

    for qnum, (ans, exp) in solutions.items():
        if qnum in questions:
            questions[qnum]["correct_option"] = ans
            if exp:
                questions[qnum]["explanation"] = exp

    for q in questions.values():
        sp = q.get("source_page", "")
        if sp:
            q["image_path"] = f"{subject}/{class_level}_ch{chapter_num:02d}/{sp}.jpg"

    out_dir = EXTRACTED_DIR / subject
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{class_level}_ch{chapter_num:02d}.json"
    ordered = [questions[k] for k in sorted(questions)]
    payload = {
        "subject": subject,
        "class_level": class_level,
        "chapter_num": chapter_num,
        "chapter_name": ch_name,
        "expected_questions": expected_q,
        "questions": ordered,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Parsed {len(ordered)}/{expected_q} questions -> {out_file.name}")
    return out_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", choices=["biology", "chemistry", "physics"])
    parser.add_argument("--class-level", choices=["XI", "XII"])
    parser.add_argument("--chapter", type=int)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if args.all:
        for subj, items in CHAPTER_CATALOG.items():
            for cls, ch_num, *_ in items:
                ocr_f = OCR_DIR / subj / f"{cls}_ch{ch_num:02d}.txt"
                if ocr_f.exists():
                    parse_chapter_ocr(subj, cls, ch_num)
    elif args.subject and args.class_level and args.chapter:
        parse_chapter_ocr(args.subject, args.class_level, args.chapter)
    else:
        parser.error("Provide --all or (--subject, --class-level, --chapter)")
