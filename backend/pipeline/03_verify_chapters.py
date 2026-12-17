"""Step 3: Verify extracted chapter JSONs against expected counts and answer-key integrity."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import EXTRACTED_DIR
from pipeline.verify_lib import verify_chapter_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Verify a specific extracted JSON file")
    args = parser.parse_args()

    files = [Path(args.file)] if args.file else sorted(EXTRACTED_DIR.rglob("*.json"))
    if not files:
        print("No extracted chapter JSONs found.")
        sys.exit(1)

    total_errors = 0
    for f in files:
        errs = verify_chapter_file(f)
        if errs:
            total_errors += len(errs)
            print(f"[FAIL] {f.name}: {len(errs)} error(s)")
            for e in errs[:10]:
                print("  -", e)
        else:
            print(f"[PASS] {f.name}")
    sys.exit(1 if total_errors else 0)
