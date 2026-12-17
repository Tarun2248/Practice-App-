"""Step 2A: Parallel Windows.Media.Ocr across all 83 split chapters."""

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHAPTER_CATALOG, DATA_DIR, PAGES_DIR

OCR_DIR = DATA_DIR / "ocr"
PS_SCRIPT = Path(__file__).resolve().parent / "win_ocr.ps1"


def process_chapter(task: Tuple[str, str, int, bool]) -> str:
    """Run win_ocr.ps1 on one chapter into backend/data/ocr/<subject>/<class>_ch<num>.txt."""
    subject, class_level, ch_num, force = task
    out_dir = OCR_DIR / subject
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{class_level}_ch{ch_num:02d}.txt"
    if out_file.exists() and not force:
        return f"[SKIP] {subject}/{out_file.name}"

    pages_dir = PAGES_DIR / subject / f"{class_level}_ch{ch_num:02d}"
    if not pages_dir.exists():
        return f"[MISSING] {pages_dir}"

    proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(PS_SCRIPT),
            "-PagesDir",
            str(pages_dir),
            "-OutFile",
            str(out_file),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return f"[ERR] {subject}/{out_file.name}: {proc.stderr.strip()[:120]}"
    return f"[OCR OK] {subject}/{out_file.name} ({proc.stdout.strip()})"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 2))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    tasks = []
    for subj, items in CHAPTER_CATALOG.items():
        for cls, ch_num, *_ in items:
            tasks.append((subj, cls, ch_num, args.force))

    print(f"Starting parallel Windows.Media.Ocr for {len(tasks)} chapters with {args.workers} workers...")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(process_chapter, t) for t in tasks]
        for idx, fut in enumerate(as_completed(futs), 1):
            print(f"[{idx}/{len(tasks)}] {fut.result()}", flush=True)
