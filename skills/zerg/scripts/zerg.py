from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
SWARM_SCRIPT = HERE.parent.parent / "swarm" / "scripts" / "swarm.py"
MIN_SEATS = 10
MAX_SEATS = 60
DEFAULT_SEATS = 30
WAVE = 10
VERIFY_ASK = 8
SCRIPT = "python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py"
VOICE_CMD = f"{SCRIPT} voice --seats 30 --studios 3 [--go]"
BRIEF_CMD = f"{SCRIPT} brief --question FILE --studios a,b,c --seats 30 --root ROOT --dir DIR"
BOARD_CMD = f"{SCRIPT} board --dir DIR"
FIRE_CMD = f"{SCRIPT} fire --dir DIR --seat SEAT"
HELP_CMD = f"{SCRIPT} help --dir DIR --seat SEAT"
CHECK_CMD = f"{SCRIPT} check --dir DIR"
REPORT_CMD = f"{SCRIPT} report --dir DIR"


def load_swarm():
    if not SWARM_SCRIPT.is_file():
        raise SystemExit("zerg: the swarm script of the plugin is missing; install the plugin again")
    spec = importlib.util.spec_from_file_location("swarm_for_zerg", SWARM_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


swarm = load_swarm()
UsageError = swarm.UsageError


def seat_count(value: int) -> int:
    if not MIN_SEATS <= value <= MAX_SEATS:
        raise UsageError(f"--seats must be {MIN_SEATS} to {MAX_SEATS}, not {value}")
    return value


def studio_list(raw: str, seats: int) -> List[str]:
    studios = swarm.names(raw, "--studios")
    known = swarm.load_lenses()
    unknown = [studio for studio in studios if studio not in known]
    if unknown:
        raise UsageError(f"--studios has unknown lens {unknown[0]!r}; known: {', '.join(sorted(known))}")
    if len(studios) < 3:
        raise UsageError(f"--studios has {len(studios)} names; give at least 3")
    if len(studios) > seats:
        raise UsageError(f"--studios has {len(studios)} names but --seats is {seats}; give at most one studio per seat")
    return studios


def plan_seats(studios: List[str], seats: int) -> List[dict]:
    per = {studio: 0 for studio in studios}
    for index in range(seats):
        per[studios[index % len(studios)]] += 1
    plan = []
    for studio in studios:
        for number in range(1, per[studio] + 1):
            plan.append({"seat": f"{studio}-{number}", "studio": studio, "number": number, "of": per[studio]})
    return plan


def seat_brief(question: str, entry: dict, rubric: str, root: Path, replies: Path) -> str:
    text = swarm.brief_text(question, entry["seat"], rubric, root, replies)
    angle = (
        f"\nYour seat: {entry['number']} of {entry['of']} in the {entry['studio']} studio. "
        "The seats of your studio split the artifact into equal parts, in reading order, one part each; "
        "you do not see their work.\n"
        f"Your ground: part {entry['number']} of {entry['of']}. Read every line of it closely. "
        "Read the rest of the artifact only for context, to follow a call or a reference out of your part.\n"
        "Report faults in your ground first. A fault outside it counts only when you can cite it.\n"
    )
    text = text.replace("- Read every line of the artifact before you answer.", "- Read every line of your ground before you answer.", 1)
    return text.replace("\nFolder to read (ROOT):", angle + "\nFolder to read (ROOT):", 1)


def state_path(base: Path) -> Path:
    return base / "zerg.json"


def load_state(raw: Path) -> dict:
    base = raw.resolve()
    path = state_path(base)
    if not path.is_file():
        raise UsageError(f"--dir {raw} has no zerg.json; run brief first")
    return json.loads(path.read_text(encoding="utf-8"))


def fired_seats(base: Path) -> List[str]:
    folder = base / "fired"
    if not folder.is_dir():
        return []
    return sorted(path.stem for path in folder.glob("*.txt"))


def count_line(seats: int, studios: int, go: bool) -> str:
    end = "You said go." if go else "Go? yes or no"
    waves = -(-seats // WAVE)
    return (
        f"**Agents: {seats} reviewers in {studios} studios, started in {waves} waves of at most {WAVE}, "
        f"at most {seats} reruns, plus 1 respawn per seat you fire and 1 helper per slow seat you pick, "
        "then at most 1 verifier per important place. "
        f"I say the exact verifier number and ask again before they start. {end}**"
    )


def cmd_voice(args: argparse.Namespace) -> int:
    seats = seat_count(args.seats)
    if not 3 <= args.studios <= min(seats, len(swarm.load_lenses())):
        raise UsageError(f"--studios must be 3 to {min(seats, len(swarm.load_lenses()))}, not {args.studios}")
    print(swarm.voice_text())
    print()
    if args.go:
        print("stage: go on to the brief. The message that ends your turn has the opening, then this line, word for word:")
    else:
        print("stage: end your turn now with a message in this voice: the opening, then this line, word for word:")
    print(count_line(seats, args.studios, args.go))
    return 0


def cmd_brief(args: argparse.Namespace) -> int:
    seats = seat_count(args.seats)
    studios = studio_list(args.studios, seats)
    if not args.question.is_file():
        raise UsageError(f"--question {args.question} is not a file")
    question = args.question.read_text(encoding="utf-8")
    if not question.strip():
        raise UsageError(f"--question {args.question} is empty")
    root = swarm.root_dir(args.root)
    base = args.dir.resolve()
    used = [path for path in (state_path(base), base / "briefs", base / "replies", base / "findings.json") if path.exists()]
    if used:
        raise SystemExit(f"zerg: {used[0]} exists; use a new --dir for each zerg")
    known = swarm.load_lenses()
    plan = plan_seats(studios, seats)
    briefs = base / "briefs"
    replies = base / "replies"
    briefs.mkdir(parents=True, exist_ok=True)
    replies.mkdir(parents=True, exist_ok=True)
    for entry in plan:
        path = briefs / f"{entry['seat']}.txt"
        path.write_text(seat_brief(question, entry, known[entry["studio"]], root, replies), encoding="utf-8")
    state = {"root": str(root), "question": question, "studios": studios, "seats": plan}
    state_path(base).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"briefs: {briefs} ({len(plan)} files, one per seat)")
    print(f"replies: {replies}")
    order = sorted(plan, key=lambda entry: (entry["number"], studios.index(entry["studio"])))
    for number, start in enumerate(range(0, len(order), WAVE), 1):
        names = ", ".join(entry["seat"] for entry in order[start:start + WAVE])
        print(f"wave {number}: {names}")
    print(
        f"agents: {len(plan)} reviewers in {len(studios)} studios, at most {len(plan)} reruns, "
        "then at most one verifier per important place; check prints the exact number"
    )
    print("stage: start wave 1 in the background, all in one message, then the next waves, each in its own message.")
    print("stage: write the bold count line before the first agent call, and end your turn with a message in the xQc voice.")
    print("stage: when agents come back, run board and end that turn with one line in the voice. All back: run check.")
    return 0


def seat_status(replies: Path, seat: str, fired: List[str]) -> str:
    if seat in fired:
        return "fired"
    if not (replies / f"{seat}.md").is_file():
        return "out"
    try:
        data, _ = swarm.read_reply(replies, seat)
    except (UnicodeDecodeError, OSError):
        data = None
    return "back" if data is not None else "back, unreadable"


def cmd_board(args: argparse.Namespace) -> int:
    state = load_state(args.dir)
    base = args.dir.resolve()
    replies = base / "replies"
    fired = fired_seats(base)
    totals: Dict[str, int] = {"back": 0, "out": 0, "fired": 0, "unreadable": 0}
    print("board:")
    for studio in state["studios"]:
        cells = []
        for entry in (e for e in state["seats"] if e["studio"] == studio):
            status = seat_status(replies, entry["seat"], fired)
            key = "unreadable" if status == "back, unreadable" else status
            totals[key] += 1
            label = f"{entry['number']}{'r' if entry.get('respawn_of') else ''}{'h' if entry.get('helps') else ''}"
            cells.append(f"{label}:{status}")
        print(f"- {studio}: {'; '.join(cells)}")
    print(
        f"totals: {totals['back']} back, {totals['out']} out, {totals['fired']} fired, "
        f"{totals['unreadable']} back but unreadable"
    )
    slow = slow_seats(state, base)
    if slow:
        print(f"slow: {', '.join(slow)}; help --seat SEAT starts one helper on the same ground")
    print("stage: say who is back, who is out and who was fired. Never what a reply says.")
    return 0


def slow_seats(state: dict, base: Path) -> List[str]:
    fired = fired_seats(base)
    replies = base / "replies"
    live = [entry for entry in state["seats"] if entry["seat"] not in fired]
    back = [entry for entry in live if (replies / f"{entry['seat']}.md").is_file()]
    if not live or len(back) * 2 < len(live):
        return []
    helped = {entry["helps"] for entry in state["seats"] if entry.get("helps")}
    return [
        entry["seat"] for entry in live
        if not (replies / f"{entry['seat']}.md").is_file()
        and not entry.get("helps") and entry["seat"] not in helped
    ]


def cmd_help(args: argparse.Namespace) -> int:
    state = load_state(args.dir)
    base = args.dir.resolve()
    seats = {entry["seat"]: entry for entry in state["seats"]}
    if args.seat not in seats:
        raise UsageError(f"--seat {args.seat!r} is not a seat of this zerg; board lists them")
    if (base / "findings.json").exists():
        raise SystemExit("zerg: check already ran; a helper comes too late")
    if args.seat not in slow_seats(state, base):
        raise SystemExit(
            f"zerg: {args.seat} is not slow; a helper goes only to a seat that is out, "
            "not fired, not a helper and not helped yet, once at least half the seats are back"
        )
    if "question" not in state:
        raise SystemExit("zerg: this zerg.json was written before helpers existed")
    entry = seats[args.seat]
    helper = {**entry, "seat": f"{args.seat}-h", "helps": args.seat}
    helper.pop("respawn_of", None)
    known = swarm.load_lenses()
    brief = base / "briefs" / f"{helper['seat']}.txt"
    brief.write_text(
        seat_brief(state["question"], helper, known[helper["studio"]], Path(state["root"]), base / "replies"),
        encoding="utf-8",
    )
    state["seats"].append(helper)
    state_path(base).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"helper: {helper['seat']} takes the ground of {args.seat}; brief {brief}")
    print("the first of the two that is back covers the ground; the other is not rerun")
    print("stage: start the helper in the background. It is one more agent: say so.")
    return 0


def cmd_fire(args: argparse.Namespace) -> int:
    state = load_state(args.dir)
    base = args.dir.resolve()
    seats = {entry["seat"]: entry for entry in state["seats"]}
    if args.seat not in seats:
        raise UsageError(f"--seat {args.seat!r} is not a seat of this zerg; board lists them")
    if args.seat in fired_seats(base):
        raise SystemExit(f"zerg: {args.seat} is already fired")
    verdicts = base / "verdicts"
    if verdicts.is_dir() and any(verdicts.glob("*.md")):
        raise SystemExit("zerg: the verifiers already answered; fire a seat before the verifiers start")
    entry = seats[args.seat]
    spawn = None
    if entry.get("respawn_of"):
        reason = f"{args.seat} was already the respawn of {entry['respawn_of']}"
    elif "question" not in state:
        reason = "this zerg.json was written before respawns existed"
    else:
        reason = ""
        spawn = {**entry, "seat": f"{args.seat}-r", "respawn_of": args.seat}
        known = swarm.load_lenses()
        brief = base / "briefs" / f"{spawn['seat']}.txt"
        brief.write_text(
            seat_brief(state["question"], spawn, known[spawn["studio"]], Path(state["root"]), base / "replies"),
            encoding="utf-8",
        )
        state["seats"].append(spawn)
        state_path(base).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    folder = base / "fired"
    folder.mkdir(exist_ok=True)
    (folder / f"{args.seat}.txt").write_text("fired\n", encoding="utf-8")
    reply = base / "replies" / f"{args.seat}.md"
    print(f"fired: {args.seat}; its reply is left out of the next check" + (" (a reply was already there)" if reply.exists() else ""))
    if spawn:
        print(f"respawn: {spawn['seat']} takes the same ground; brief {base / 'briefs' / (spawn['seat'] + '.txt')}")
        print("stage: start the respawn in the background with its brief. It is one more agent: say so.")
        print("stage: wait until the respawn is back, then run check. Never rerun a respawn that is still out.")
    else:
        print(f"no respawn: {reason}; its ground stays uncovered")
        if (base / "findings.json").exists():
            print("stage: run check again before the verifiers start.")
    print("stage: stop the fired agent if it still runs.")
    return 0


def active_seats(state: dict, base: Path) -> List[str]:
    fired = fired_seats(base)
    replies = base / "replies"
    seats = [entry["seat"] for entry in state["seats"] if entry["seat"] not in fired]
    for entry in state["seats"]:
        partner = entry.get("helps")
        if not partner:
            continue
        helper = entry["seat"]
        helper_back = (replies / f"{helper}.md").is_file()
        partner_back = (replies / f"{partner}.md").is_file()
        if helper_back and not partner_back and partner in seats:
            seats.remove(partner)
            print(f"covered: {partner} by its helper {helper}")
        elif not helper_back and helper in seats and (partner_back or partner not in seats):
            seats.remove(helper)
            print(f"covered: helper {helper} is not needed")
        elif not helper_back and helper in seats:
            seats.remove(helper)
    return seats


def cmd_check(args: argparse.Namespace) -> int:
    state = load_state(args.dir)
    base = args.dir.resolve()
    seats = active_seats(state, base)
    if len(seats) < 3:
        raise SystemExit(f"zerg: only {len(seats)} seats are not fired; a zerg needs at least 3 to check")
    replies = base / "replies"
    for name in seats:
        reply = replies / f"{name}.md"
        try:
            if reply.is_file():
                reply.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            junk = base / "unreadable"
            junk.mkdir(exist_ok=True)
            reply.replace(junk / reply.name)
            print(f"unreadable: {name} wrote a reply that is not UTF-8; moved to {junk}")
    for name in fired_seats(base):
        reply = replies / f"{name}.md"
        if reply.is_file():
            target = base / "fired" / f"{name}.md"
            reply.replace(target)
    original = swarm.lens_list
    swarm.lens_list = lambda raw: swarm.names(raw, "--seats")
    try:
        namespace = argparse.Namespace(lenses=",".join(seats), root=Path(state["root"]), dir=args.dir)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = swarm.cmd_check(namespace)
    finally:
        swarm.lens_list = original
    groups = list((base / "verify").glob("G*.txt"))
    ask = code == 0 and len(groups) > VERIFY_ASK
    for line in out.getvalue().splitlines():
        if ask and line.startswith("stage:"):
            continue
        print(line)
    if ask:
        print(f"stage: {len(groups)} verifiers is more than {VERIFY_ASK}. Start none yet.")
        print("stage: end your turn with the exact number in bold and wait for a new go. Then start them in waves of at most 10.")
    return code


def cmd_report(args: argparse.Namespace) -> int:
    load_state(args.dir)
    base = args.dir.resolve()
    findings = base / "findings.json"
    if findings.is_file():
        checked = {row["lens"] for row in json.loads(findings.read_text(encoding="utf-8")).get("lenses", [])}
        late = [seat for seat in fired_seats(base) if seat in checked]
        if late:
            raise SystemExit(f"zerg: {late[0]} was fired after the check; run check again, then verify, then report")
    code = swarm.cmd_report(argparse.Namespace(dir=args.dir))
    print(f"fired: {', '.join(fired_seats(base)) or 'none'}")
    return code


def parser() -> argparse.ArgumentParser:
    top = swarm.Parser(prog="zerg.py")
    sub = top.add_subparsers(dest="command", parser_class=swarm.Parser)
    sub.required = True
    voice = sub.add_parser("voice")
    voice.add_argument("--seats", type=int, default=DEFAULT_SEATS)
    voice.add_argument("--studios", type=int, required=True)
    voice.add_argument("--go", action="store_true")
    voice.set_defaults(run=cmd_voice)
    brief = sub.add_parser("brief")
    brief.add_argument("--question", type=Path, required=True)
    brief.add_argument("--studios", required=True)
    brief.add_argument("--seats", type=int, default=DEFAULT_SEATS)
    brief.add_argument("--root", type=Path, required=True)
    brief.add_argument("--dir", type=Path, required=True)
    brief.set_defaults(run=cmd_brief)
    for name, run in (("board", cmd_board), ("check", cmd_check), ("report", cmd_report)):
        command = sub.add_parser(name)
        command.add_argument("--dir", type=Path, required=True)
        command.set_defaults(run=run)
    helper = sub.add_parser("help")
    helper.add_argument("--dir", type=Path, required=True)
    helper.add_argument("--seat", required=True)
    helper.set_defaults(run=cmd_help)
    fire = sub.add_parser("fire")
    fire.add_argument("--dir", type=Path, required=True)
    fire.add_argument("--seat", required=True)
    fire.set_defaults(run=cmd_fire)
    return top


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else ""
    usage = {
        "voice": VOICE_CMD, "brief": BRIEF_CMD, "board": BOARD_CMD,
        "fire": FIRE_CMD, "help": HELP_CMD, "check": CHECK_CMD, "report": REPORT_CMD,
    }.get(command, f"{BRIEF_CMD}\n  {CHECK_CMD}\n  {REPORT_CMD}")
    try:
        args = parser().parse_args(argv)
        return args.run(args)
    except UsageError as error:
        print(f"zerg: {error}\ncorrect command:\n  {usage}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
