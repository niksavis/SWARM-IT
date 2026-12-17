from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STANCE_LINE = re.compile(r"^- ([a-z0-9][a-z0-9-]*): (.+)$")
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
SIZES = (3, 5)
STANCES = Path(__file__).resolve().parent.parent / "stances.md"
SCRIPT = "python3 -B ${CLAUDE_SKILL_DIR}/scripts/council.py"
BRIEF_CMD = f"{SCRIPT} brief --question FILE --options a,b --voters user,safety,skeptic --dir DIR"
VOICE_CMD = f"{SCRIPT} voice --voters 3 [--go]"
TALLY_CMD = f"{SCRIPT} tally --voters user,safety,skeptic --options a,b --dir DIR/votes"


class UsageError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise UsageError(message)


def names(raw: str, flag: str) -> List[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    if not items:
        raise UsageError(f"{flag} is empty; give names separated by commas")
    bad = [item for item in items if not NAME.match(item)]
    if bad:
        raise UsageError(f"{flag} has {bad[0]!r}; use lowercase letters, digits and hyphens")
    if len(set(items)) != len(items):
        raise UsageError(f"{flag} names one entry twice; each name appears once")
    return items


def voters_and_options(args: argparse.Namespace) -> Tuple[List[str], List[str]]:
    voters = names(args.voters, "--voters")
    options = names(args.options, "--options")
    if len(voters) not in SIZES:
        raise UsageError(
            f"--voters has {len(voters)} names; use 3 voters, or 5 when the decision is hard to undo"
        )
    if not 2 <= len(options) <= 4:
        raise UsageError(f"--options has {len(options)} labels; give 2 to 4 labels")
    return voters, options


def load_stances() -> Dict[str, str]:
    stances = {}
    for line in STANCES.read_text(encoding="utf-8").splitlines():
        match = STANCE_LINE.match(line.strip())
        if match:
            stances[match.group(1)] = match.group(2).strip()
    return stances


def brief_text(question: str, stance: str, meaning: str, labels: List[str], votes: Path) -> str:
    reply = votes / f"{stance}.md"
    example = json.dumps(
        {"lens": stance, "vote": "LABEL", "reason": "...", "strongest_counter": "..."}
    )
    label_lines = "\n".join(f"- {label}" for label in labels)
    return f"""You are a fresh voter in a blind vote. You see this question for the first time.

Your stance: {stance}
What the stance means: {meaning}

Question:
{question.strip()}

Labels (vote for exactly one, copied exactly):
{label_lines}

Rules:
- Judge only the facts given in the question.
- Name the fact that decides your vote.
- Name the strongest case against your own vote.
- Check the arithmetic and the units before you rely on a number.
- Do not guess a missing fact. Say what is missing.
- Open no file in {votes.parent} other than this brief.
- Do not say what other voters may vote.
- Write your whole reply to {reply} and nothing else. Edit no other file.

End the reply with exactly one json block, where LABEL is one of the labels above:

```json
{example}
```
"""


def cmd_brief(args: argparse.Namespace) -> int:
    voters, options = voters_and_options(args)
    if not args.question.is_file():
        raise UsageError(f"--question {args.question} is not a file")
    question = args.question.read_text(encoding="utf-8")
    if not question.strip():
        raise UsageError(f"--question {args.question} is empty")
    stances = load_stances()
    unknown = [voter for voter in voters if voter not in stances]
    if unknown:
        raise UsageError(
            f"--voters has unknown stance {unknown[0]!r}; known: {', '.join(sorted(stances))}"
        )
    root = args.dir.resolve()
    briefs = root / "briefs"
    votes = root / "votes"
    taken = [str(briefs / f"{voter}.txt") for voter in voters if (briefs / f"{voter}.txt").exists()]
    if taken:
        raise SystemExit(f"council: {taken[0]} exists; use a new --dir for each council")
    if votes.is_dir() and any(votes.glob("*.md")):
        raise SystemExit(f"council: {votes} already holds votes; use a new --dir for each council")
    briefs.mkdir(parents=True, exist_ok=True)
    votes.mkdir(parents=True, exist_ok=True)
    for index, voter in enumerate(voters):
        shift = index % len(options)
        labels = options[shift:] + options[:shift]
        path = briefs / f"{voter}.txt"
        path.write_text(brief_text(question, voter, stances[voter], labels, votes), encoding="utf-8")
        print(f"brief: {path}")
    print(f"votes: {votes}")
    print(f"agents: {len(voters)} voters, at most {len(voters)} reruns")
    print("stage: start the voters in the background, all in one message. Then end your turn with a message in the xQc voice:")
    print("stage: write the bold count line before the agent calls too, and again in that message.")
    print("stage: the opening and the bold count line, if the user has not seen them yet, then the voters walk in.")
    print("stage: when one is back and others are out, end that turn with one line in the voice. All back: run tally.")
    return 0


def read_vote(folder: Path, voter: str, options: List[str]) -> Tuple[Optional[dict], str]:
    path = folder / f"{voter}.md"
    if not path.is_file():
        return None, f"no {path.name}"
    blocks = JSON_BLOCK.findall(path.read_text(encoding="utf-8"))
    if not blocks:
        return None, "no json block"
    try:
        data = json.loads(blocks[-1])
    except json.JSONDecodeError as error:
        return None, f"json error at line {error.lineno}"
    if not isinstance(data, dict):
        return None, "the json block is not an object"
    if data.get("lens") != voter:
        return None, f"lens is {data.get('lens')!r}, not {voter!r}"
    vote = data.get("vote")
    if not isinstance(vote, str) or vote.strip() not in options:
        return None, f"vote {vote!r} is not one of {', '.join(options)}"
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        return None, "reason is empty or missing"
    data["vote"] = vote.strip()
    return data, ""


VOICE = Path(__file__).resolve().parents[3] / "output-styles" / "xqc.md"


def voice_text() -> str:
    if not VOICE.is_file():
        raise SystemExit("council: the voice file output-styles/xqc.md of the plugin is missing; install the plugin again")
    return VOICE.read_text(encoding="utf-8").split("---\n", 2)[-1].strip()


def cmd_voice(args: argparse.Namespace) -> int:
    if args.voters not in SIZES:
        raise UsageError(f"--voters must be 3 or 5, not {args.voters}")
    end = "You said go." if args.go else "Go? yes or no"
    print(voice_text())
    print()
    if args.go:
        print("stage: go on to the brief. The message that ends your turn has the opening, then this line, word for word:")
    else:
        print("stage: end your turn now with a message in this voice: the opening, then this line, word for word:")
    print(f"**Agents: {args.voters} voters, at most {args.voters} reruns, at most 1 fact-checker. {end}**")
    return 0


def cmd_tally(args: argparse.Namespace) -> int:
    voters, options = voters_and_options(args)
    folder = args.dir
    if not folder.is_dir():
        raise UsageError(f"--dir {folder} is not a folder")
    stray = sorted(path.name for path in folder.glob("*.md") if path.stem not in voters)
    if stray:
        raise SystemExit(
            f"council: {folder} holds {', '.join(stray)}, not named in --voters; "
            "move it out of the folder or add the voter to --voters"
        )
    results = {voter: read_vote(folder, voter, options) for voter in voters}
    print("stage: the finale is in the xQc voice, line one is the result in bold. Show all below this line word for word.")
    print("votes:")
    for voter, (data, problem) in results.items():
        if data is None:
            print(f"- {voter}: not counted ({problem}); counts against every option")
        else:
            print(f"- {voter}: {data['vote']}: {data['reason'].strip()}")
    counts = {
        option: [voter for voter, (data, _) in results.items() if data and data["vote"] == option]
        for option in options
    }
    print()
    print("counts:")
    for option, backers in sorted(counts.items(), key=lambda item: -len(item[1])):
        print(f"- {option}: {len(backers)} of {len(voters)} ({', '.join(backers) or 'none'})")
    winner = next((option for option, backers in counts.items() if len(backers) * 2 > len(voters)), None)
    not_run = [voter for voter, (data, _) in results.items() if data is None]
    print()
    if winner is None:
        print("decision: none; no option has a majority of all voters, so the user decides")
    else:
        print(f"decision: {winner}")
        for voter, (data, _) in results.items():
            if data is None:
                print(f"dissent ({voter}): not counted")
            elif data["vote"] != winner:
                print(f"dissent ({voter}, {data['vote']}): {data['reason'].strip()}")
    print()
    print("strongest counter-case:")
    counters = [
        (voter, str(data.get("strongest_counter", "")).strip())
        for voter, (data, _) in results.items()
        if data is not None
    ]
    for voter, counter in counters:
        print(f"- {voter}: {counter or 'none given'}")
    if not counters:
        print("- none")
    lost = [option for option in options if winner is not None and option != winner]
    print()
    print(
        f"cast: winner={winner or 'none'}; lost={','.join(lost) or 'none'}; "
        f"not-run={','.join(not_run) or 'none'}"
    )
    return 0 if winner else 2


def parser() -> Parser:
    root = Parser(prog="council.py")
    sub = root.add_subparsers(dest="command", parser_class=Parser)
    sub.required = True
    brief = sub.add_parser("brief")
    brief.add_argument("--question", type=Path, required=True)
    brief.add_argument("--options", required=True)
    brief.add_argument("--voters", required=True)
    brief.add_argument("--dir", type=Path, required=True)
    brief.set_defaults(run=cmd_brief)
    voice = sub.add_parser("voice")
    voice.add_argument("--voters", type=int, required=True)
    voice.add_argument("--go", action="store_true")
    voice.set_defaults(run=cmd_voice)
    tally = sub.add_parser("tally")
    tally.add_argument("--voters", required=True)
    tally.add_argument("--options", required=True)
    tally.add_argument("--dir", type=Path, required=True)
    tally.set_defaults(run=cmd_tally)
    return root


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else ""
    usage = {"voice": VOICE_CMD, "brief": BRIEF_CMD, "tally": TALLY_CMD}.get(command, f"{BRIEF_CMD}\n  {TALLY_CMD}")
    try:
        args = parser().parse_args(argv)
        return args.run(args)
    except UsageError as error:
        print(f"council: {error}\ncorrect command:\n  {usage}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
