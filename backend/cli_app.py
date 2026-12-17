"""Terminal-first test harness for practice24x7 backend."""

import time
from typing import Optional

from ai_tutor import ask_question_doubt, chat_with_tutor
from tracker_db import (
    create_mock_test,
    create_or_get_user,
    finish_mock_test,
    get_attempt_history,
    get_chapters,
    get_leaderboard,
    get_next_question,
    get_progress_summary,
    get_subjects_summary,
    get_weak_chapters,
    init_db,
    list_users,
    record_attempt,
    toggle_bookmark,
)


def select_profile() -> dict:
    users = list_users()
    print("\n=== practice24x7 Terminal ===")
    if users:
        print("Existing profiles:")
        for u in users:
            print(f"  [{u['id']}] {u['name']} (Goal: {u['daily_goal']}/day)")
    name = input("Enter profile name (or new friend name): ").strip() or "Aspirant"
    user = create_or_get_user(name)
    print(f"Active profile: {user['name']} (id={user['id']})")
    return user


def run_practice(user_id: int) -> None:
    subjects = get_subjects_summary()
    print("\n--- Subjects ---")
    for idx, s in enumerate(subjects, 1):
        print(
            f"  [{idx}] {s['subject'].title()} "
            f"(Ingested: {s['ingested_questions']} / Expected: {s['expected_questions']})"
        )
    choice = input("Select subject number (or Enter to cancel): ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(subjects)):
        return
    subj = subjects[int(choice) - 1]["subject"]

    chapters = [c for c in get_chapters(subj, user_id) if c["ingested_questions"] > 0]
    if not chapters:
        print(f"No ingested questions in {subj} yet. Run pipeline/04_ingest_sqlite.py first.")
        return

    print(f"\n--- {subj.title()} Chapters with Questions ---")
    for idx, c in enumerate(chapters, 1):
        print(
            f"  [{idx}] {c['class_level']} Ch {c['chapter_num']}: {c['chapter_name']} "
            f"({c['ingested_questions']} Qs | Attempted: {c.get('attempted', 0)} | Acc: {c.get('accuracy', 0)}%)"
        )
    ch_choice = input("Select chapter number: ").strip()
    if not ch_choice.isdigit() or not (1 <= int(ch_choice) <= len(chapters)):
        return
    ch = chapters[int(ch_choice) - 1]
    mode = input("Mode [unattempted / wrong / bookmarked / all] (default: unattempted): ").strip() or "unattempted"

    offset = 0
    while True:
        q = get_next_question(user_id, ch["id"], mode=mode, offset=offset)
        if not q:
            print("\nNo more questions in this mode!")
            break
        print(f"\nQ{q['question_num']} ({q['year'] or 'PYQ'}) [{q['topic']}]")
        print(q["question_text"])
        print(f"  (1) {q['option_a']}")
        print(f"  (2) {q['option_b']}")
        print(f"  (3) {q['option_c']}")
        print(f"  (4) {q['option_d']}")
        t0 = time.time()
        while True:
            ans = input("\nYour choice [1/2/3/4, S=Skip, B=Bookmark, AI <doubt>, Q=Quit]: ").strip()
            if ans.upper() == "Q":
                return
            if ans.upper() == "B":
                state = toggle_bookmark(user_id, q["id"])
                print("Bookmarked!" if state else "Bookmark removed.")
                continue
            if ans.upper().startswith("AI"):
                doubt = ans[2:].strip() or "Explain this question step by step."
                res = ask_question_doubt(user_id, q["id"], doubt)
                print(f"\n[Route: {res['route']}] {res['reply']}")
                continue
            elapsed = int(time.time() - t0)
            selected: Optional[int] = None
            if ans.upper() == "S":
                selected = None
            elif ans in ("1", "2", "3", "4"):
                selected = int(ans)
            else:
                print("Invalid input.")
                continue
            res = record_attempt(user_id, q["id"], selected, time_spent_sec=elapsed)
            status = "CORRECT (+4)" if res["is_correct"] else ("SKIPPED (0)" if selected is None else "WRONG (-1)")
            print(f"\nResult: {status} | Official Answer: ({res['correct_option']}) | Time: {elapsed}s")
            if res["explanation"]:
                print(f"Explanation: {res['explanation']}")
            if mode == "all":
                offset += 1
            break


def run_mock_test(user_id: int) -> None:
    subj = input("Subject filter [all / biology / chemistry / physics] (default: all): ").strip() or "all"
    cnt_str = input("Number of questions (default: 5): ").strip() or "5"
    cnt = int(cnt_str) if cnt_str.isdigit() else 5
    mt = create_mock_test(user_id, f"Custom {subj.title()} Mock", subject_filter=subj, num_questions=cnt)
    if not mt["questions"]:
        print("No ingested questions available for this filter.")
        return
    print(f"\nStarted '{mt['title']}' ({len(mt['questions'])} Qs, Max Score: {mt['max_score']})")
    for idx, q in enumerate(mt["questions"], 1):
        print(f"\n[{idx}/{len(mt['questions'])}] {q['subject'].title()} | {q['chapter_name']}")
        print(q["question_text"])
        print(f"  (1) {q['option_a']}\n  (2) {q['option_b']}\n  (3) {q['option_c']}\n  (4) {q['option_d']}")
        t0 = time.time()
        ans = input("Choice [1/2/3/4 or S=Skip]: ").strip()
        selected = int(ans) if ans in ("1", "2", "3", "4") else None
        record_attempt(user_id, q["id"], selected, int(time.time() - t0), mock_test_id=mt["mock_test_id"])
    summary = finish_mock_test(mt["mock_test_id"])
    print(f"\nMock Test Finished! Score: {summary['total_score']} / {summary['max_score']} (Correct: {summary['correct']}/{summary['attempted']})")


def show_history(user_id: int) -> None:
    status = input("Filter [all / correct / wrong / skipped] (default: all): ").strip() or "all"
    rows = get_attempt_history(user_id, status=status, limit=20)
    print(f"\n--- Attempt History ({len(rows)} shown) ---")
    for r in rows:
        print(
            f"  [{r['attempted_at'][:19]}] {r['subject'].title()} Ch{r['chapter_num']} Q{r['question_num']} "
            f"| Sel: {r['selected_option']} | Ans: {r['correct_option']} | Marks: {r['marks_awarded']:+d} | {r['time_spent_sec']}s"
        )


def run_ai_chat(user_id: int) -> None:
    print("\n--- 4-Path AI Chat (type 'exit' to return) ---")
    while True:
        msg = input("You: ").strip()
        if msg.lower() in ("exit", "quit", "q"):
            break
        if not msg:
            continue
        res = chat_with_tutor(user_id, msg)
        print(f"AI [Route: {res['route']}]: {res['reply']}\n")


def main() -> None:
    init_db()
    user = select_profile()
    while True:
        print(
            "\nMenu:\n"
            "  [1] Practice 1-by-1\n"
            "  [2] Custom Mock Test\n"
            "  [3] Attempt History\n"
            "  [4] Progress & Weak Chapters\n"
            "  [5] Friend Leaderboard\n"
            "  [6] 4-Path AI Chat\n"
            "  [0] Exit"
        )
        cmd = input("Select: ").strip()
        if cmd == "1":
            run_practice(user["id"])
        elif cmd == "2":
            run_mock_test(user["id"])
        elif cmd == "3":
            show_history(user["id"])
        elif cmd == "4":
            p = get_progress_summary(user["id"])
            print("\nProgress:", p)
            print("Weak Chapters:", get_weak_chapters(user["id"]))
        elif cmd == "5":
            print("\n--- Leaderboard ---")
            for row in get_leaderboard():
                print(f"  {row['name']}: {row['total_marks']} marks ({row['total_correct']}/{row['total_attempts']} correct)")
        elif cmd == "6":
            run_ai_chat(user["id"])
        elif cmd == "0":
            break


if __name__ == "__main__":
    main()
