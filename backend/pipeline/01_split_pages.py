"""Step 1: Decode Polotno JSON pages into chapter-organized single-page JPEGs."""

import argparse
import base64
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHAPTER_CATALOG, PAGES_DIR, SOURCE_JSONS


def parse_book_page(label: str) -> Tuple[str, int]:
    """Convert 'A-12' or 'B-5' into ('A', 12)."""
    prefix, num = label.split("-")
    return prefix.strip(), int(num.strip())


def build_page_index_map(subject: str, total_json_pages: int) -> Dict[str, List[Tuple[int, str]]]:
    """Map book page labels ('A-1', 'B-1', ...) to (json_page_1idx, half='full'|'left'|'right')."""
    mapping: Dict[str, List[Tuple[int, str]]] = {}

    def add(label: str, jpage: int, half: str) -> None:
        mapping.setdefault(label, []).append((jpage, half))

    if subject == "chemistry":
        # 1..5 front matter, 6 = A-1 (full), 7..65 = A-2..A-119 (spreads), 66 = A-120/B-1, 67..135 = B-2..B-139, 136 = B-140
        add("A-1", 6, "full")
        for jp in range(7, 66):
            left_n = 2 * (jp - 6)
            add(f"A-{left_n}", jp, "left")
            add(f"A-{left_n + 1}", jp, "right")
        add("A-120", 66, "left")
        add("B-1", 66, "right")
        for jp in range(67, 136):
            left_n = 2 * (jp - 66)
            add(f"B-{left_n}", jp, "left")
            add(f"B-{left_n + 1}", jp, "right")
        add("B-140", 136, "full")

    elif subject == "physics":
        # 1..5 front matter, 6..16 = A-1..A-11 (full), 17..84 = A-12..A-147 (spreads), 85 = A-148/B-1, 86..171 = B-2..B-172
        for jp in range(6, 17):
            add(f"A-{jp - 5}", jp, "full")
        for jp in range(17, 85):
            left_n = 12 + 2 * (jp - 17)
            add(f"A-{left_n}", jp, "left")
            add(f"A-{left_n + 1}", jp, "right")
        add("A-148", 85, "left")
        add("B-1", 85, "right")
        for jp in range(86, total_json_pages + 1):
            left_n = 2 + 2 * (jp - 86)
            add(f"B-{left_n}", jp, "left")
            if jp < 171:
                add(f"B-{left_n + 1}", jp, "right")

    elif subject == "biology":
        # 1..5 front matter, 6..41 = A-1..A-36 (full), 42 = A-37 (full), 43..136 = A-38..A-225 (spreads), 137 = A-228/B-1, 138..237 = B-2..B-200
        for jp in range(6, 42):
            add(f"A-{jp - 5}", jp, "full")
        add("A-37", 42, "full")
        for jp in range(43, 137):
            left_n = 38 + 2 * (jp - 43)
            add(f"A-{left_n}", jp, "left")
            add(f"A-{left_n + 1}", jp, "right")
        add("A-228", 137, "left")
        add("B-1", 137, "right")
        for jp in range(138, total_json_pages + 1):
            left_n = 2 + 2 * (jp - 138)
            add(f"B-{left_n}", jp, "left")
            if jp < 237:
                add(f"B-{left_n + 1}", jp, "right")

    return mapping


def split_subject(subject: str, target_class: str = "", target_chapter: int = 0) -> None:
    """Decode and split pages for one chapter or an entire subject (opening the big JSON only once)."""
    subject = subject.lower()
    json_path = SOURCE_JSONS[subject]
    with open(json_path, "r", encoding="utf-8") as f:
        pages = json.load(f).get("pages", [])
    page_map = build_page_index_map(subject, len(pages))

    chapters = CHAPTER_CATALOG[subject]
    if target_class and target_chapter:
        chapters = [c for c in chapters if c[0] == target_class.upper() and c[1] == target_chapter]

    for class_level, chapter_num, ch_name, start_p, end_p, _ in chapters:
        prefix, start_num = parse_book_page(start_p)
        _, end_num = parse_book_page(end_p)
        out_dir = PAGES_DIR / subject / f"{class_level}_ch{chapter_num:02d}"
        out_dir.mkdir(parents=True, exist_ok=True)
        saved = 0
        for pnum in range(start_num, end_num + 1):
            label = f"{prefix}-{pnum}"
            dest = out_dir / f"{label}.jpg"
            if dest.exists():
                saved += 1
                continue
            for jp_idx, half in page_map.get(label, []):
                b64 = pages[jp_idx - 1]["children"][0]["src"].split(",", 1)[1]
                raw_path = out_dir / f"_tmp_{jp_idx}.jpg"
                raw_path.write_bytes(base64.b64decode(b64))
                with Image.open(raw_path) as im:
                    im = ImageOps.exif_transpose(im)
                    w, h = im.size
                    if half == "full":
                        crop = im
                    elif w > h:
                        crop = im.crop((0, 0, w // 2, h)) if half == "left" else im.crop((w // 2, 0, w, h))
                    else:
                        half_im = im.crop((0, 0, w, h // 2)) if half == "left" else im.crop((0, h // 2, w, h))
                        crop = half_im.rotate(90, expand=True)
                    crop.save(dest, quality=90)
                    saved += 1
                raw_path.unlink(missing_ok=True)
        print(f"Split {saved} page(s) for {subject} {class_level} Ch {chapter_num} ({ch_name})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", choices=["biology", "chemistry", "physics"])
    parser.add_argument("--class-level", choices=["XI", "XII"], default="")
    parser.add_argument("--chapter", type=int, default=0)
    parser.add_argument("--all", action="store_true", help="Split all 3 subjects (83 chapters)")
    args = parser.parse_args()
    if args.all:
        for subj in ("biology", "chemistry", "physics"):
            split_subject(subj)
    elif args.subject:
        split_subject(args.subject, args.class_level, args.chapter)
    else:
        parser.error("Provide --all or --subject")
