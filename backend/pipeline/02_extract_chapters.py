"""Step 2: Extract structured MCQs from split chapter pages via RapidOCR + Groq LLM."""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image
from rapidocr_onnxruntime import RapidOCR

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHAPTER_CATALOG, EXTRACTED_DIR, GROQ_API_KEY, GROQ_CHAT_MODEL, PAGES_DIR
from pipeline.verify_lib import verify_chapter_file

QUESTIONS_PROMPT = """You are parsing OCR text from a NEET Previous Year Questions textbook chapter.
Extract EVERY numbered MCQ stem (1..N) from the chapter text, even if a question spans across a page break.
Return ONLY a valid JSON object:
{"questions": [
  {
    "question_num": int,
    "topic": str,
    "year": str,
    "question_text": str (use LaTeX $...$ for math/formulas),
    "option_a": str,
    "option_b": str,
    "option_c": str,
    "option_d": str,
    "has_diagram": bool,
    "source_page": str
  }
]}
Output valid JSON only."""

ANSWERS_PROMPT = """You are parsing the Hints & Solutions (and Answer Key) OCR text from a NEET PYQ textbook chapter.
Extract the official answer number (1, 2, 3, or 4) and explanation for EVERY question number (1..N).
Prefer the explicit `(1)/(2)/(3)/(4)` at the start of each numbered Hints & Solutions item over table grids.
Return ONLY a valid JSON object:
{"answers": [{"question_num": int, "correct_option": int, "explanation": str}]}
Output valid JSON only."""


def ocr_page_column_ordered(ocr_engine: RapidOCR, img_path: Path, max_width: int = 1200) -> str:
    """Resize to max_width for speed, run RapidOCR, and order left column then right column."""
    with Image.open(img_path) as im:
        w, h = im.size
        if w > max_width:
            nh = int(h * (max_width / w))
            im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            im.convert("RGB").save(tmp_path, format="JPEG", quality=88)
        width = im.size[0]

    try:
        result, _ = ocr_engine(str(tmp_path))
    finally:
        tmp_path.unlink(missing_ok=True)

    if not result:
        return ""

    mid_x = width * 0.48
    left_col, right_col = [], []
    for box, text, _ in result:
        xs = [pt[0] for pt in box]
        ys = [pt[1] for pt in box]
        x_min, x_max = min(xs), max(xs)
        y_top = min(ys)
        if x_min < mid_x and (x_max - x_min) > width * 0.55:
            left_col.append((y_top, x_min, text))
        elif (x_min + x_max) / 2 < mid_x:
            left_col.append((y_top, x_min, text))
        else:
            right_col.append((y_top, x_min, text))

    left_col.sort(key=lambda t: (round(t[0] / 12), t[1]))
    right_col.sort(key=lambda t: (round(t[0] / 12), t[1]))
    return "\n".join([t[2] for t in left_col] + ["--- RIGHT COLUMN ---"] + [t[2] for t in right_col])


def call_llm_with_retry(client: Any, sys_prompt: str, user_text: str, retries: int = 4) -> Dict[str, Any]:
    """Call Groq LLM with retry on rate limits."""
    for attempt in range(retries):
        try:
            resp = client.chat.completions.create(
                model=GROQ_CHAT_MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_text},
                ],
            )
            raw = resp.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(raw)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 2 ** (attempt + 1)
            print(f"  [Retry {attempt + 1}] {e} — waiting {wait}s...")
            time.sleep(wait)
    return {}


def extract_chapter(
    subject: str,
    class_level: str,
    chapter_num: int,
    force: bool = False,
    ocr_engine: RapidOCR = None,
) -> Path:
    """Extract a chapter's split pages into a structured JSON file."""
    subject = subject.lower()
    class_level = class_level.upper()
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not set in backend/.env.")

    out_dir = EXTRACTED_DIR / subject
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{class_level}_ch{chapter_num:02d}.json"
    if out_file.exists() and not force:
        if not verify_chapter_file(out_file):
            print(f"[SKIP] {out_file.name} already verified.")
            return out_file

    from groq import Groq

    client = Groq(api_key=GROQ_API_KEY)
    ocr = ocr_engine or RapidOCR()
    pages_dir = PAGES_DIR / subject / f"{class_level}_ch{chapter_num:02d}"
    if not pages_dir.exists():
        raise FileNotFoundError(f"Split pages not found at {pages_dir}. Run 01_split_pages.py first.")

    ch_info = next(
        c for c in CHAPTER_CATALOG[subject] if c[0] == class_level and c[1] == chapter_num
    )
    _, _, ch_name, _, _, expected_q = ch_info

    image_files = sorted(
        pages_dir.glob("*.jpg"),
        key=lambda p: (p.stem.split("-")[0], int(p.stem.split("-")[1])),
    )

    page_texts: List[str] = []
    for img_path in image_files:
        txt = ocr_page_column_ordered(ocr, img_path)
        page_texts.append(f"=== PAGE {img_path.stem} ===\n{txt}")

    # Split chapter OCR into question pages vs solution pages (or send in overlapping chunks if large)
    q_chunks: List[str] = []
    a_chunks: List[str] = []
    in_solutions = False
    for pt in page_texts:
        if "Hints & Solutions" in pt or "Hints &Solution" in pt or "ANSWER KEY" in pt:
            in_solutions = True
        if not in_solutions:
            q_chunks.append(pt)
        else:
            a_chunks.append(pt)
            if "ANSWER KEY" in pt and "Hints & Solutions" not in pt:
                q_chunks.append(pt)

    if not q_chunks:
        q_chunks = page_texts
    if not a_chunks:
        a_chunks = page_texts

    questions_by_num: Dict[int, Dict[str, Any]] = {}
    # Process question chunks in batches of up to 4 pages with 1-page overlap for cross-page questions
    batch_size = 4
    for i in range(0, len(q_chunks), batch_size - 1 if len(q_chunks) > batch_size else len(q_chunks)):
        batch = "\n\n".join(q_chunks[i : i + batch_size])
        parsed = call_llm_with_retry(
            client,
            QUESTIONS_PROMPT,
            f"Chapter: {ch_name} (Expected 1..{expected_q})\n\n{batch}",
        )
        for q in parsed.get("questions", []):
            qnum = int(q["question_num"])
            existing = questions_by_num.get(qnum)
            if not existing or (
                len(q.get("option_d", "")) > len(existing.get("option_d", ""))
            ):
                questions_by_num[qnum] = q
        if i + batch_size >= len(q_chunks):
            break

    answers_by_num: Dict[int, Dict[str, Any]] = {}
    for i in range(0, len(a_chunks), batch_size):
        batch = "\n\n".join(a_chunks[i : i + batch_size])
        parsed = call_llm_with_retry(
            client,
            ANSWERS_PROMPT,
            f"Chapter: {ch_name} (Expected 1..{expected_q})\n\n{batch}",
        )
        for ans in parsed.get("answers", []):
            qnum = int(ans["question_num"])
            if ans.get("correct_option") in (1, 2, 3, 4):
                answers_by_num[qnum] = ans

    for qnum, q in questions_by_num.items():
        ans = answers_by_num.get(qnum, {})
        q["correct_option"] = ans.get("correct_option", q.get("correct_option", 0))
        q["explanation"] = ans.get("explanation", q.get("explanation", ""))

    ordered: List[Dict[str, Any]] = [questions_by_num[k] for k in sorted(questions_by_num)]
    payload = {
        "subject": subject,
        "class_level": class_level,
        "chapter_num": chapter_num,
        "chapter_name": ch_name,
        "expected_questions": expected_q,
        "questions": ordered,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Extracted {len(ordered)}/{expected_q} questions -> {out_file.name}")
    return out_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", choices=["biology", "chemistry", "physics"])
    parser.add_argument("--class-level", choices=["XI", "XII"])
    parser.add_argument("--chapter", type=int)
    parser.add_argument("--all", action="store_true", help="Extract all 83 chapters")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    shared_ocr = RapidOCR()
    if args.all:
        for subj, items in CHAPTER_CATALOG.items():
            for cls, ch_num, *_ in items:
                extract_chapter(subj, cls, ch_num, force=args.force, ocr_engine=shared_ocr)
    elif args.subject and args.class_level and args.chapter:
        extract_chapter(args.subject, args.class_level, args.chapter, force=args.force, ocr_engine=shared_ocr)
    else:
        parser.error("Provide --all or (--subject, --class-level, --chapter)")
