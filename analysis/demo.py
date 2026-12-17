"""Run the analysis on saved fixture files and print the result.

Usage (from the repo root):
    py -3.12 -m analysis.demo "C:/Users/Rady shawer/darb-data/darb-fixtures" HANDLE
"""

import json
import sys
from pathlib import Path

from .recommend import recommend
from .weakness import analyze

ENGLISH = {
    "failed_many": "failed {failed} of {attempted} problems near your level",
    "many_wrong": "{avg_wrong} wrong attempts per problem on average",
    "core_not_practised": "core topic for your level that you have not practised yet",
    "core_few_solved": "core topic: only {solved} solved near your level",
}


def reason_text(reason: dict) -> str:
    return ENGLISH[reason["code"]].format(**reason)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit('Usage: py -3.12 -m analysis.demo <fixtures-folder> <handle>')
    folder, handle = Path(sys.argv[1]), sys.argv[2]

    users = json.loads((folder / "users.json").read_text(encoding="utf-8"))
    user = next((u for u in users if u["handle"].lower() == handle.lower()), None)
    if user is None:
        sys.exit(f"{handle} is not in users.json — run fetch_fixtures.py with it first.")
    submissions = json.loads((folder / f"{user['handle']}_status.json").read_text(encoding="utf-8"))
    problemset = json.loads((folder / "problems.json").read_text(encoding="utf-8"))

    result = analyze(submissions, user.get("rating"))
    print(f"\n{user['handle']} — rating used: {result['rating']} "
          f"— problems solved: {len(result['solved_keys'])}\n")

    print("Weakest topics:")
    for i, st in enumerate(result["weakest"], 1):
        print(f"  {i}. {st.tag:<24} score {st.score:.2f}  "
              f"(tried {st.attempted}, solved {st.solved}, failed {st.failed})")
        for why in st.reasons:
            print(f"       - {reason_text(why)}")

    print("\nRecommended problems:")
    for rec in recommend(problemset, result["weakest"], result["solved_keys"], result["rating"]):
        print(f"  [{rec.for_tag}] {rec.key:<7} {rec.rating}  {rec.name}  ({rec.solved_count} solvers)")
        print(f"      {rec.url}")


if __name__ == "__main__":
    main()
