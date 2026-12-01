"""Record and total the time spent on the project (Docs/timelog.csv).

Usage (from the repository root, standard library only):
    python Tools/timelog.py add --who claude --kind ai --minutes 45 --phase setup --note "建仓库并迁移工具"
    python Tools/timelog.py add --who user --kind human --minutes 10 --phase review --note "看白模截图"
    python Tools/timelog.py summary

kind   ai     an agent working on its own (the wall-clock length of the agent's turn)
       human  time a person spent: writing the request, reviewing, deciding, fixing by hand
who    claude, codex, gemini, user, or another short name
phase  one short word that groups rows: setup, data, blockout, refs, materials, building,
       ground, vegetation, lighting, capture, video ... add a new word when none fits

One row per working session or turn. Agents add their own row when a task ends and state the
minutes as measured from timestamps (shell `date` at start and end), not as an estimate.
Rows are append-only; a wrong row is corrected by adding a negative row that names it.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parents[1] / "Docs" / "timelog.csv"
FIELDS = ["logged_at", "who", "kind", "minutes", "phase", "note"]


def add(args) -> int:
    if args.kind not in ("ai", "human"):
        print("kind must be ai or human")
        return 2
    new_file = not LOG.exists()
    with LOG.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            writer.writeheader()
        writer.writerow({
            "logged_at": datetime.now().astimezone().isoformat(timespec="minutes"),
            "who": args.who, "kind": args.kind, "minutes": f"{args.minutes:g}",
            "phase": args.phase, "note": args.note,
        })
    print(f"logged {args.minutes:g} min ({args.kind}, {args.who}, {args.phase})")
    return 0


def summary(_args) -> int:
    if not LOG.exists():
        print("no rows yet")
        return 0
    by_kind, by_phase, by_who = defaultdict(float), defaultdict(lambda: defaultdict(float)), defaultdict(float)
    with LOG.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            minutes = float(row["minutes"])
            by_kind[row["kind"]] += minutes
            by_phase[row["phase"]][row["kind"]] += minutes
            by_who[row["who"]] += minutes

    def hours(minutes):
        return f"{minutes / 60:.1f} h"

    total = sum(by_kind.values())
    print(f"| 合计 | {hours(total)} |\n| --- | --- |")
    print(f"| AI 执行 | {hours(by_kind['ai'])} |\n| 人工投入 | {hours(by_kind['human'])} |\n")
    print("| 阶段 | AI | 人工 |\n| --- | --- | --- |")
    for phase, kinds in sorted(by_phase.items(), key=lambda item: -sum(item[1].values())):
        print(f"| {phase} | {hours(kinds['ai'])} | {hours(kinds['human'])} |")
    print("\n| 谁 | 时间 |\n| --- | --- |")
    for who, minutes in sorted(by_who.items(), key=lambda item: -item[1]):
        print(f"| {who} | {hours(minutes)} |")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    add_parser = commands.add_parser("add")
    add_parser.add_argument("--who", required=True)
    add_parser.add_argument("--kind", required=True)
    add_parser.add_argument("--minutes", required=True, type=float)
    add_parser.add_argument("--phase", required=True)
    add_parser.add_argument("--note", required=True)
    add_parser.set_defaults(run=add)
    commands.add_parser("summary").set_defaults(run=summary)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
