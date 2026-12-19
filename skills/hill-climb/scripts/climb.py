from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import shlex
import shutil
import statistics
import string
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PROPERTY_LINE = re.compile(r"^(?:- )?([a-z0-9][a-z0-9-]*): (.+)$")
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
QUOTED_GRADE = re.compile(r"^[0-9]{1,2}(\.[05])?$")
CITE = re.compile(r"^\s*`?([^\s:`]+):(\d+)")
SPACED = re.compile(r"^\s*`?([^:`\n]+):(\d+)")
RESERVED = ("briefs", "replies", "checker.txt", "checker.md")
MIN_PROPERTIES = 3
MAX_PROPERTIES = 7
MAX_CAP = 8
GOOD = 8
SEVERITIES = ("important", "nit")
CHECKS = ("confirmed", "refuted", "unclear")
GRADERS = {
    "builder": "Check that it works for every input and every step. Follow each path from start to end "
               "and look for a case it does not handle.",
    "breaker": "Try to make it fail. Use boundaries, empty input, the wrong order of steps and a failure "
               "halfway through. Look for the state it leaves behind.",
    "user": "Check that it does what the intent asks. Read it as the person who has to use it and look "
            "for a step or result that person cannot act on.",
}
SCRIPT = "python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py"
USAGE = {
    "voice": f"{SCRIPT} voice [--cap N] [--go] [--metric]",
    "start": f"{SCRIPT} start --artifact FILE --properties FILE --intent FILE --dir DIR [--cap N]",
    "brief": f"{SCRIPT} brief --dir DIR",
    "check": f"{SCRIPT} check --dir DIR",
    "score": f"{SCRIPT} score --dir DIR",
    "revise": f"{SCRIPT} revise --dir DIR --file FILE --note TEXT",
    "finish": f"{SCRIPT} finish --dir DIR --out FILE",
    "metric-start": f"{SCRIPT} metric-start --dir DIR --direction lower|higher --target NUMBER --cwd FOLDER "
                    "--measure CMD --gate CMD [--runs N] [--attempts N] [--cap N] [--frozen a,b] [--timeout S]",
    "metric-try": f"{SCRIPT} metric-try --dir DIR --hypothesis TEXT",
}


VOICE = Path(__file__).resolve().parents[3] / "output-styles" / "xqc.md"


class UsageError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise UsageError(message)


def fail(message: str) -> None:
    raise SystemExit(f"climb: {message}")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: float) -> str:
    return f"{value:g}"


def read_text_file(path: Path, flag: str) -> str:
    if not path.is_file():
        raise UsageError(f"{flag} {path} is not a file")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise UsageError(f"{flag} {path} is empty")
    return text


def load_properties(path: Path) -> Dict[str, str]:
    text = read_text_file(path, "--properties")
    found: Dict[str, str] = {}
    for count, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        match = PROPERTY_LINE.match(line.strip())
        if not match:
            raise UsageError(f"--properties line {count} is not 'name: what a 10 means'")
        if match.group(1) in found:
            raise UsageError(f"--properties names {match.group(1)!r} twice; each name appears once")
        found[match.group(1)] = match.group(2).strip()
    if not MIN_PROPERTIES <= len(found) <= MAX_PROPERTIES:
        raise UsageError(f"--properties has {len(found)} lines; give 3 to 7")
    return found


def state_path(base: Path) -> Path:
    return base / "climb.json"


def load(base: Path) -> dict:
    path = state_path(base)
    if not path.is_file():
        raise UsageError(f"--dir {base} has no climb.json; run start first")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        fail(f"{path} is malformed; start a new climb")
    return {}


def save(base: Path, state: dict) -> None:
    state_path(base).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def version_file(base: Path, state: dict, number_: int) -> Path:
    return base / "versions" / f"v{number_}" / state["name"]


def cmd_start(args: argparse.Namespace) -> int:
    if not args.artifact.is_file():
        raise UsageError(f"--artifact {args.artifact} is not a file")
    properties = load_properties(args.properties)
    intent = read_text_file(args.intent, "--intent").strip()
    if not 1 <= args.cap <= MAX_CAP:
        raise UsageError(f"--cap is {args.cap}; give 1 to {MAX_CAP}")
    base = args.dir.resolve()
    if state_path(base).exists():
        fail(f"{base} already holds a climb; use a new --dir for each climb")
    name = args.artifact.name
    if name in RESERVED:
        raise UsageError(f"--artifact is named {name}, a name the script uses itself; copy it to another name")
    state = {
        "name": name,
        "intent": intent,
        "properties": properties,
        "cap": args.cap,
        "versions": [{"number": 1, "from": None, "note": "original", "sha": sha(args.artifact)}],
        "rounds": [],
        "best": None,
        "streak": 0,
        "decision": None,
    }
    target = version_file(base, state, 1)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.artifact, target)
    save(base, state)
    print(f"v1: {target}")
    print("properties (frozen):")
    for key, ten in properties.items():
        print(f"- {key}: {ten}")
    print(
        f"agents: 3 graders and 1 checker per round, at most {args.cap} rounds, "
        f"so at most {4 * args.cap}, plus reruns"
    )
    return 0


def neutral_name(base: Path) -> str:
    while True:
        name = "".join(secrets.choice(string.ascii_lowercase) for _ in range(10))
        if not (base / "copies" / name).exists():
            return name


def grader_brief(state: dict, grader: str, artifact: Path, folder: Path) -> str:
    reply = folder / "replies" / f"{grader}.md"
    tens = "\n".join(f"- {key}: {ten}" for key, ten in state["properties"].items())
    example = json.dumps({
        "lens": grader,
        "grades": {key: "0-10" for key in state["properties"]},
        "findings": [{"severity": "important|nit", "claim": "...", "evidence": "path:line ...", "fix": "..."}],
    })
    return f"""You are a fresh grader. You see this artifact for the first time.

Your stance: {grader}
{GRADERS[grader]}

The artifact: {artifact}
Folder to read (ROOT): {folder}

The intent, in the words of the person who asked:
{state["intent"]}

Properties to grade, each with what a 10 means:
{tens}

Rules:
- Read every line of the artifact before you answer.
- Grade each property from 0 to 10, in whole or half numbers. Write it as a plain number, without quotes.
- A grade under 8 needs a finding that explains it.
- Report a fault only when you can name the input or situation that breaks it and the wrong result.
- Before you report a finding, re-read the cited lines and try to prove the finding wrong. Drop it when the artifact already handles the case.
- The claim says in one sentence what is wrong. Do not repeat a statement of the artifact as the claim.
- Evidence starts with path:line, relative to ROOT, at the place of the fault itself. One finding per fault.
- Severity: important (a wrong result, data loss, a security hole, a step that cannot work) or nit.
- Give a fix for each important finding.
- No finding is a valid result.
- Edit no file.
- Open no file in {folder.parent.parent} other than this brief and the artifact.
- Write your whole reply to {reply} and nothing else.

End the reply with exactly one json block, with a grade for every property and the findings list (empty when there is no finding):

```json
{example}
```
"""


def current_round(state: dict) -> Optional[dict]:
    if state["rounds"] and state["rounds"][-1]["stage"] != "scored":
        return state["rounds"][-1]
    return None


def cmd_brief(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    if state["decision"] and state["decision"].startswith("stop"):
        fail(f"the climb stopped ({state['decision']}); run finish, or start a new climb to go past it")
    if current_round(state):
        fail("this round already has briefs; run check")
    graded = len(state["rounds"])
    if graded >= len(state["versions"]):
        fail("every version is graded; run revise with the next version first")
    number_ = graded + 1
    folder_name = neutral_name(base)
    folder = base / "copies" / folder_name
    artifact = folder / state["name"]
    (folder / "briefs").mkdir(parents=True)
    (folder / "replies").mkdir()
    shutil.copyfile(version_file(base, state, number_), artifact)
    for grader in GRADERS:
        path = folder / "briefs" / f"{grader}.txt"
        path.write_text(grader_brief(state, grader, artifact, folder), encoding="utf-8")
        print(f"brief: {path}")
    print(f"replies: {folder / 'replies'}")
    state["rounds"].append({"version": number_, "folder": folder_name, "stage": "briefed"})
    save(base, state)
    print("agents: 3 graders")
    print("stage: start the graders in the background, then end your turn with a message in the xQc voice:")
    if len(state["rounds"]) == 1:
        print("stage: write the bold count line before the agent calls too, and again in that message.")
        print("stage: the opening, the frozen properties and the bold count line, if the user has not seen them, then the judges sit down.")
    else:
        print("stage: the score of the round before with its exact totals, what the gym fixed, then the new judges sit down.")
    print("stage: when one is back and others are out, end that turn with one line in the voice. All back: run check.")
    return 0


def text_field(item: dict, key: str) -> Optional[str]:
    value = item.get(key, "")
    if value is None:
        value = ""
    return value.strip() if isinstance(value, str) else None


def last_json(path: Path) -> Tuple[Optional[object], str]:
    if not path.is_file():
        return None, f"no {path.name}"
    blocks = JSON_BLOCK.findall(path.read_text(encoding="utf-8"))
    if not blocks:
        return None, "no json block"
    try:
        return json.loads(blocks[-1]), ""
    except json.JSONDecodeError as error:
        return None, f"json error at line {error.lineno}"


def plain_grade(value: object) -> object:
    if isinstance(value, str) and QUOTED_GRADE.match(value):
        return float(value)
    return value


def valid_grade(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return 0 <= value <= 10 and float(value * 2).is_integer()


def read_reply(folder: Path, grader: str, properties: Dict[str, str]) -> Tuple[Optional[dict], str]:
    data, problem = last_json(folder / f"{grader}.md")
    if problem:
        return None, problem
    if not isinstance(data, dict):
        return None, "the json block is not an object"
    if data.get("lens") != grader:
        return None, f"lens is {data.get('lens')!r}, not {grader!r}"
    grades = data.get("grades")
    if not isinstance(grades, dict):
        return None, "grades is not an object"
    unknown = sorted(set(grades) - set(properties))
    if unknown:
        return None, f"unknown property {unknown[0]!r}"
    grades = {key: plain_grade(value) for key, value in grades.items()}
    for key in properties:
        if key not in grades:
            return None, f"no grade for {key!r}"
        if not valid_grade(grades[key]):
            return None, f"grade for {key!r} is {grades[key]!r}, not a whole or half number from 0 to 10"
    findings = data.get("findings", [])
    if not isinstance(findings, list):
        return None, "findings is not a list"
    clean = []
    for count, item in enumerate(findings, 1):
        if not isinstance(item, dict):
            return None, f"finding {count} is not an object"
        if item.get("severity") not in SEVERITIES:
            return None, f"finding {count} has severity {item.get('severity')!r}, not one of {', '.join(SEVERITIES)}"
        fields = {key: text_field(item, key) for key in ("claim", "evidence", "fix")}
        bad = [key for key, value in fields.items() if value is None]
        if bad:
            return None, f"finding {count} has a {bad[0]} that is not text"
        if not fields["claim"]:
            return None, f"finding {count} has no claim"
        clean.append({"severity": item["severity"], **fields})
    low = [key for key in properties if grades[key] < GOOD]
    if low and not clean:
        return None, f"grade for {low[0]!r} is under {GOOD} with no finding"
    return {"grades": {key: float(grades[key]) for key in properties}, "findings": clean}, ""


def below_root(root: Path, given: Path) -> Path:
    for size in range(len(given.parts) - 1, 0, -1):
        rest = Path(*given.parts[size:])
        if given.parts[:size] == root.parts[-size:] and (root / rest).is_file():
            return rest
    return given


def match_citation(root: Path, evidence: str) -> Optional[re.Match]:
    spaced = SPACED.match(evidence)
    if spaced and " " in spaced.group(1) and (root / spaced.group(1)).is_file():
        return spaced
    return CITE.match(evidence)


def cite(root: Path, evidence: str) -> Tuple[Optional[str], Optional[int], str]:
    match = match_citation(root, evidence)
    if not match:
        return None, None, "UNCITED"
    raw, line = match.group(1), int(match.group(2))
    given = Path(raw)
    if ".." in given.parts:
        return raw, line, "BAD-CITATION: the path uses .."
    if not given.is_absolute() and not (root / given).exists():
        given = below_root(root, given)
    target = (given if given.is_absolute() else root / given).resolve()
    try:
        relative = target.relative_to(root).as_posix()
    except ValueError:
        return raw, line, "BAD-CITATION: the path is outside ROOT"
    if not target.is_file():
        return relative, line, "BAD-CITATION: no such file"
    try:
        count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return relative, line, "BAD-CITATION: the file cannot be read"
    if not 1 <= line <= count:
        return relative, line, f"BAD-CITATION: the file has {count} lines"
    return relative, line, "ok"


def place(finding: dict) -> str:
    if finding["path"] is None:
        return "no path:line"
    return f"{finding['path']}:{finding['line']}"


def checker_brief(state: dict, members: List[dict], folder: Path) -> str:
    reply = folder / "checker.md"
    lines = []
    for finding in members:
        lines.append(f"{finding['id']}: {finding['claim']}")
        lines.append(f"  evidence: {finding['evidence']}")
        if finding["fix"]:
            lines.append(f"  proposed fix: {finding['fix']}")
    example = json.dumps({
        "verdicts": [
            {"id": finding["id"], "verdict": "confirmed|refuted|unclear", "input": "...", "wrong_result": "...",
             "why": "..."}
            for finding in members
        ],
    })
    listing = "\n".join(lines)
    return f"""You are a fresh checker. You did not write these findings. Do not trust the claims.

The artifact: {folder / state["name"]}
Folder to read (ROOT): {folder}

The intent, in the words of the person who asked:
{state["intent"]}

Findings to check:
{listing}

Rules, for each finding id:
- Read the cited lines and every line they depend on.
- confirmed: only when you can name the concrete input or situation and the wrong result it gives. Put them in input and wrong_result.
- refuted: when the artifact handles the case or the claim is wrong.
- unclear: in every other case.
- Edit no file.
- Open no file in {folder.parent.parent} other than this brief and the artifact.
- Write your whole reply to {reply} and nothing else.

End the reply with exactly one json block, with one verdict per id:

```json
{example}
```
"""


def cmd_check(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    row = current_round(state)
    if row is None:
        fail("no round waits for a check; run brief first")
    folder = base / "copies" / row["folder"]
    replies = folder / "replies"
    stray = sorted(path.name for path in replies.glob("*.md") if path.stem not in GRADERS)
    if stray:
        fail(f"{replies} holds {', '.join(stray)}, not a grader of this climb; move it out")
    results: Dict[str, dict] = {}
    problems: Dict[str, str] = {}
    for grader in GRADERS:
        data, problem = read_reply(replies, grader, state["properties"])
        if data is None:
            problems[grader] = problem
        else:
            results[grader] = data
    print("graders:")
    for grader in GRADERS:
        if grader in problems:
            print(f"- {grader}: not run ({problems[grader]})")
        else:
            print(f"- {grader}: ran, {len(results[grader]['findings'])} findings")
    if problems:
        print("agents: 0 checkers; the round is not scored with fewer than 3 graders")
        print(f"rerun once with the same brief: {', '.join(problems)}")
        return 1
    findings = []
    for grader, data in results.items():
        for item in data["findings"]:
            path, line, citation = cite(folder, item["evidence"])
            findings.append({"lens": grader, **item, "path": path, "line": line, "citation": citation})
    rank = {severity: index for index, severity in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (rank[f["severity"]], f["path"] is None, f["path"] or "", f["line"] or 0, f["lens"]))
    for index, finding in enumerate(findings, 1):
        finding["id"] = f"F{index}"
    members = [f for f in findings if f["severity"] == "important" and f["citation"] == "ok"]
    brief = folder / "checker.txt"
    if brief.exists():
        brief.unlink()
    if members:
        brief.write_text(checker_brief(state, members, folder), encoding="utf-8")
    row["grades"] = {grader: data["grades"] for grader, data in results.items()}
    row["findings"] = findings
    row["checked"] = [f["id"] for f in members]
    row["stage"] = "checked"
    save(base, state)
    print()
    print("findings:")
    for finding in findings:
        mark = "to check" if finding in members else finding["citation"]
        print(f"- {finding['id']} {finding['severity']} {finding['lens']} {place(finding)} [{mark}]: {finding['claim']}")
    if not findings:
        print("- none")
    print()
    if members:
        print(f"checker brief: {brief}")
        print(f"checker reply: {folder / 'checker.md'}")
        print("agents: 1 checker")
        print("stage: start the checker in the background, then end your turn with one or two lines in the xQc voice.")
    else:
        print("agents: 0")
    return 0


def read_checker(path: Path, ids: List[str]) -> Tuple[Dict[str, dict], str]:
    data, problem = last_json(path)
    if problem:
        return {}, problem
    if not isinstance(data, dict) or not isinstance(data.get("verdicts"), list):
        return {}, "verdicts is not a list"
    found: Dict[str, dict] = {}
    for item in data["verdicts"]:
        if not isinstance(item, dict) or item.get("id") not in ids:
            continue
        if item.get("verdict") not in CHECKS:
            return {}, f"{item['id']} has verdict {item.get('verdict')!r}, not one of {', '.join(CHECKS)}"
        if item["id"] in found:
            return {}, f"{item['id']} has two verdicts"
        found[item["id"]] = {key: str(item.get(key, "") or "").strip() for key in ("input", "wrong_result", "why")}
        found[item["id"]]["verdict"] = item["verdict"]
    missing = [fid for fid in ids if fid not in found]
    if missing:
        return {}, f"no verdict for {', '.join(missing)}"
    return found, ""


def verdict_of(row: dict, best: Optional[dict]) -> str:
    if best is None:
        return "BASE"
    if row["open"] < best["open"] or (row["open"] == best["open"] and row["total"] > best["total"]):
        return "BETTER"
    if row["open"] == best["open"] and row["total"] == best["total"]:
        return "EQUAL"
    return "WORSE"


def round_of(state: dict, version: int) -> Optional[dict]:
    for row in state["rounds"]:
        if row["version"] == version and row["stage"] == "scored":
            return row
    return None


def confirmed_of(row: dict) -> List[dict]:
    return [f for f in row["findings"] if f.get("verdict") == "confirmed"]


def print_confirmed(findings: List[dict]) -> None:
    for finding in findings:
        print(f"- {finding['id']} {place(finding)}: {finding['claim']}")
        print(f"  fix: {finding['fix'] or 'none given'}")
        print(f"  input: {finding['input'] or 'none given'}; wrong result: {finding['wrong_result'] or 'none given'}")
    if not findings:
        print("- none")


def cmd_score(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    row = current_round(state)
    if row is None or row["stage"] != "checked":
        fail("no checked round waits for a score; run brief and check first")
    folder = base / "copies" / row["folder"]
    results: Dict[str, dict] = {}
    if row["checked"]:
        results, problem = read_checker(folder / "checker.md", row["checked"])
        if problem:
            print(f"checker: not run ({problem})")
            print("rerun the checker once with the same brief; the round is not scored")
            return 1
    for finding in row["findings"]:
        result = results.get(finding["id"])
        finding["verdict"] = result["verdict"] if result else None
        for key in ("input", "wrong_result", "why"):
            finding[key] = result[key] if result else ""
    properties = list(state["properties"])
    medians = {key: float(statistics.median(row["grades"][g][key] for g in GRADERS)) for key in properties}
    row["medians"] = medians
    row["total"] = round(statistics.mean(medians.values()), 2)
    confirmed = confirmed_of(row)
    row["open"] = len(confirmed)
    best_row = round_of(state, state["best"]) if state["best"] else None
    row["verdict"] = verdict_of(row, best_row)
    row["stage"] = "scored"
    version = row["version"]
    if row["verdict"] in ("BASE", "BETTER"):
        state["best"] = version
        state["streak"] = 0
    else:
        state["streak"] += 1
    scored = sum(1 for r in state["rounds"] if r["stage"] == "scored")
    unresolved = [
        f for f in row["findings"]
        if f["severity"] == "important" and f["verdict"] not in ("confirmed", "refuted")
    ]
    if row["open"] == 0 and all(value >= GOOD for value in medians.values()):
        decision = "stop: unclear" if unresolved else "stop: clean"
    elif state["streak"] >= 2:
        decision = "stop: flat"
    elif scored >= state["cap"]:
        decision = "stop: cap"
    else:
        decision = f"continue from v{state['best']}"
    state["decision"] = decision
    save(base, state)
    width = max(len("property"), *(len(key) for key in properties))
    print(f"round table, v{version}:")
    print(f"{'property':<{width}}  " + "  ".join(f"{g:>7}" for g in GRADERS) + "   median")
    for key in properties:
        cells = "  ".join(f"{number(row['grades'][g][key]):>7}" for g in GRADERS)
        print(f"{key:<{width}}  {cells}  {number(medians[key]):>7}")
    print(f"total: {number(row['total'])}")
    print(f"open: {row['open']}")
    print(f"verdict: {row['verdict']}")
    print()
    print("confirmed:")
    print_confirmed(confirmed)
    print()
    print("refuted:")
    refuted = [f for f in row["findings"] if f["verdict"] == "refuted"]
    for finding in refuted:
        print(f"- {finding['id']} {place(finding)}: {finding['claim']}")
        print(f"  reason: {finding['why'] or 'none given'}")
    if not refuted:
        print("- none")
    print()
    print("unclear and unchecked:")
    others = [f for f in row["findings"] if f["severity"] == "important" and f["verdict"] not in ("confirmed", "refuted")]
    for finding in others:
        mark = "UNCLEAR" if finding["verdict"] == "unclear" else f"UNCHECKED: {finding['citation']}"
        print(f"- {finding['id']} {place(finding)} [{mark}]: {finding['claim']}")
    if not others:
        print("- none")
    nits = [f for f in row["findings"] if f["severity"] == "nit"]
    print(f"nits: {len(nits)}")
    print()
    if state["best"] != version and decision.startswith("continue"):
        print(f"to fix in v{state['best']}:")
        print_confirmed(confirmed_of(round_of(state, state["best"])))
        print()
    print(f"best: v{state['best']}")
    print(f"decision: {decision}")
    if decision.startswith("continue"):
        print(f"revise from: {version_file(base, state, state['best'])}")
    worse = [f"v{r['version']}" for r in state["rounds"] if r.get("verdict") == "WORSE"]
    fixed = []
    if row["verdict"] == "BETTER" and row["open"] == 0:
        parent = next(v for v in state["versions"] if v["number"] == version)["from"]
        parent_row = round_of(state, parent) if parent else None
        if parent_row:
            fixed = [f"{place(f)}" for f in confirmed_of(parent_row)]
    print(f"cast: best=v{state['best']}; worse={','.join(worse) or 'none'}; fixed={','.join(fixed) or 'none'}")
    return 0


def cmd_revise(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    if not args.file.is_file():
        raise UsageError(f"--file {args.file} is not a file")
    note = " ".join(args.note.split())
    if not note:
        raise UsageError("--note is empty; say what changed")
    decision = state["decision"] or ""
    if not decision.startswith("continue") or current_round(state) or len(state["versions"]) > len(state["rounds"]):
        fail(f"revise runs only after score said continue; the last decision is {decision or 'none'}")
    digest = sha(args.file)
    for version in state["versions"]:
        if version["sha"] == digest:
            fail(f"--file is identical to v{version['number']}; nothing changed")
    number_ = len(state["versions"]) + 1
    entry = {"number": number_, "from": state["best"], "note": note, "sha": digest}
    target = version_file(base, state, number_)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.file, target)
    state["versions"].append(entry)
    save(base, state)
    print(f"v{number_}: {target}")
    print(f"made from: v{state['best']}")
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    if not state["best"]:
        fail("no version is scored yet; nothing to finish")
    out = args.out
    if not out.parent.is_dir():
        raise UsageError(f"--out {out}: the folder {out.parent} does not exist")
    known = (state["versions"][0]["sha"], state["versions"][state["best"] - 1]["sha"])
    if out.exists() and (not out.is_file() or sha(out) not in known):
        fail(f"{out} exists and is neither the original v1 nor the best version; refusing to overwrite it")
    shutil.copyfile(version_file(base, state, state["best"]), out)
    rows = []
    for version in state["versions"]:
        row = round_of(state, version["number"])
        note = version["note"] if version["from"] is None else f"from v{version['from']}: {version['note']}"
        rows.append((
            f"v{version['number']}",
            number(row["total"]) if row else "-",
            str(row["open"]) if row else "-",
            row["verdict"] if row else "-",
            note,
        ))
    head = ("version", "total", "open", "verdict", "note")
    widths = [max(len(head[i]), *(len(r[i]) for r in rows)) for i in range(4)]
    print("stage: the finale is in the xQc voice, line one is the result in bold. Show all below this line word for word.")
    for cells in [head] + rows:
        print("  ".join(cells[i].ljust(widths[i]) for i in range(4)) + "  " + cells[4])
    print(f"best: v{state['best']}")
    print(f"decision: {state['decision']}")
    print(f"out: {out}")
    return 0


def run_command(argv: List[str], cwd: str, timeout: float) -> Tuple[Optional[int], str, str]:
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "", f"timed out after {number(timeout)} s"
    except OSError as error:
        return None, "", f"cannot run {argv[0]}: {error.strerror or error}"
    return done.returncode, done.stdout, ""


def gate(state: dict) -> str:
    code, _, problem = run_command(state["gate"], state["cwd"], state["timeout"])
    if problem:
        return f"gate {problem}"
    if code != 0:
        return f"gate failed with exit {code}"
    return ""


def measure(state: dict) -> Tuple[List[float], str]:
    values = []
    for count in range(1, state["runs"] + 1):
        code, out, problem = run_command(state["measure"], state["cwd"], state["timeout"])
        if problem:
            return values, f"measure run {count} {problem}"
        if code != 0:
            return values, f"measure run {count} failed with exit {code}"
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        try:
            values.append(float(lines[-1]))
        except (IndexError, ValueError):
            return values, f"measure run {count} printed no number on its last line"
    return values, ""


def frozen_hashes(cwd: Path, raw: str) -> Dict[str, str]:
    found = {}
    for item in [part.strip() for part in raw.split(",") if part.strip()]:
        path = Path(item) if Path(item).is_absolute() else cwd / item
        if not path.is_file():
            raise UsageError(f"--frozen {item} is not a file")
        found[str(path.resolve())] = sha(path)
    return found


def command(raw: str, flag: str) -> List[str]:
    try:
        argv = shlex.split(raw)
    except ValueError as error:
        raise UsageError(f"{flag} cannot be split: {error}")
    if not argv:
        raise UsageError(f"{flag} is empty")
    return argv


def append_row(base: Path, cells: List[str]) -> None:
    clean = [" ".join(str(cell).split()) for cell in cells]
    with (base / "decisions.tsv").open("a", encoding="utf-8") as handle:
        handle.write("\t".join(clean) + "\n")


def cmd_metric_start(args: argparse.Namespace) -> int:
    if not 3 <= args.runs <= 15:
        raise UsageError(f"--runs is {args.runs}; give 3 to 15")
    if not 1 <= args.cap <= 50:
        raise UsageError(f"--cap is {args.cap}; give 1 to 50")
    if not 0 <= args.attempts <= args.cap:
        raise UsageError(f"--attempts is {args.attempts}; give 0 to --cap ({args.cap})")
    if args.timeout <= 0:
        raise UsageError("--timeout must be above 0")
    if not args.cwd.is_dir():
        raise UsageError(f"--cwd {args.cwd} is not a folder")
    cwd = args.cwd.resolve()
    state = {
        "cwd": str(cwd),
        "measure": command(args.measure, "--measure"),
        "gate": command(args.gate, "--gate"),
        "runs": args.runs,
        "direction": args.direction,
        "target": args.target,
        "attempts": args.attempts,
        "cap": args.cap,
        "timeout": args.timeout,
        "frozen": frozen_hashes(cwd, args.frozen),
        "tries": [],
        "decision": None,
    }
    base = args.dir.resolve()
    if (base / "metric.json").exists():
        fail(f"{base} already holds a metric climb; use a new --dir")
    problem = gate(state)
    if problem:
        fail(f"{problem} before any change; make it pass first")
    values, problem = measure(state)
    if problem:
        fail(f"{problem} before any change; fix the measure command first")
    state["baseline"] = float(statistics.median(values))
    state["noise"] = max(values) - min(values)
    state["best"] = state["baseline"]
    state["best_noise"] = state["noise"]
    state["values"] = values
    base.mkdir(parents=True, exist_ok=True)
    (base / "metric.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    (base / "decisions.tsv").write_text(
        "attempt\thypothesis\tgate\tmedian\tnoise\tbest\tdecision\treason\n", encoding="utf-8"
    )
    append_row(base, ["0", "baseline", "green", number(state["baseline"]), number(state["noise"]),
                      number(state["best"]), "BASE", f"{len(values)} runs"])
    print(f"baseline: {number(state['baseline'])} (median of {len(values)} runs: {', '.join(map(number, values))})")
    print(f"noise: {number(state['noise'])}")
    print(f"frozen: {len(state['frozen'])} files, plus the measure and gate commands")
    print("agents: 0 started by this script; each attempt is made by the lead or one fresh agent")
    return 0


def cmd_metric_try(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    path = base / "metric.json"
    if not path.is_file():
        raise UsageError(f"--dir {args.dir} has no metric.json; run metric-start first")
    hypothesis = " ".join(args.hypothesis.split())
    if not hypothesis:
        raise UsageError("--hypothesis is empty; name the mechanism of this attempt")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state["decision"] and state["decision"].startswith("stop"):
        fail(f"the climb stopped ({state['decision']}); start a new climb to go past it")
    for name, digest in state["frozen"].items():
        if not Path(name).is_file() or sha(Path(name)) != digest:
            fail(f"frozen file {name} changed; restore it, the attempt is refused and not counted")
    attempt = len(state["tries"]) + 1
    median = noise = None
    decision, reason = "REVERT", ""
    problem = gate(state)
    if problem:
        reason = problem
    else:
        values, problem = measure(state)
        if problem:
            reason = problem
        else:
            median = float(statistics.median(values))
            noise = max(values) - min(values)
            gain = state["best"] - median if state["direction"] == "lower" else median - state["best"]
            bar = max(noise, state["best_noise"])
            if gain > bar:
                decision, reason = "KEEP", f"gain {number(gain)} is above the noise {number(bar)}"
                state["best"], state["best_noise"] = median, noise
            else:
                reason = f"gain {number(gain)} is not above the noise {number(bar)}"
    state["tries"].append({"hypothesis": hypothesis, "median": median, "noise": noise,
                           "decision": decision, "reason": reason})
    reached = state["best"] <= state["target"] if state["direction"] == "lower" else state["best"] >= state["target"]
    if reached and attempt >= state["attempts"]:
        state["decision"] = "stop: target"
    elif attempt >= state["cap"]:
        state["decision"] = "stop: cap"
    else:
        state["decision"] = "continue"
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    append_row(base, [str(attempt), hypothesis, "red" if reason.startswith("gate") else "green",
                      "-" if median is None else number(median), "-" if noise is None else number(noise),
                      number(state["best"]), decision, reason])
    print(f"attempt {attempt}: {decision} ({reason})")
    if median is not None:
        print(f"median: {number(median)}; noise: {number(noise)}")
    print(f"best: {number(state['best'])}; baseline: {number(state['baseline'])}; target: {number(state['target'])}")
    if decision == "REVERT":
        print(f"undo exactly the files changed in attempt {attempt}; this script changes no file")
    print(f"decision: {state['decision']}")
    return 0


def cmd_voice(args: argparse.Namespace) -> int:
    if not 1 <= args.cap <= MAX_CAP:
        raise UsageError(f"--cap must be 1 to {MAX_CAP}, not {args.cap}")
    if not VOICE.is_file():
        fail("the voice file output-styles/xqc.md of the plugin is missing; install the plugin again")
    print(VOICE.read_text(encoding="utf-8").split("---\n", 2)[-1].strip())
    print()
    if args.metric:
        print("stage: in metric mode the script starts no agents. Say that in the opening, then agree on the numbers with the user.")
        return 0
    if args.go:
        print("stage: go on to start and brief. The message that ends your turn has the opening, the properties, then this line, word for word:")
    else:
        print("stage: end your turn with a message in this voice: the opening, the properties, then this line, word for word:")
    rounds = "1 round" if args.cap == 1 else f"{args.cap} rounds"
    end = "You said go." if args.go else "Go? yes or no"
    print(
        f"**Agents: 4 per round, at most {rounds}, so at most {4 * args.cap}, "
        f"plus at most one rerun each. {end}**"
    )
    return 0


def cmd_board(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state = load(base)
    if not state["rounds"]:
        print("board: no round yet; run brief")
        return 0
    row = state["rounds"][-1]
    folder = base / "copies" / row["folder"]
    print(f"board, round {len(state['rounds'])}, stage {row['stage']}:")
    for grader in GRADERS:
        reply = folder / "replies" / f"{grader}.md"
        if not reply.is_file():
            status = "out"
        else:
            try:
                data, _ = read_reply(folder / "replies", grader, state["properties"])
            except (UnicodeDecodeError, OSError):
                data = None
            status = "back" if data is not None else "back, unreadable"
        print(f"- {grader}: {status}")
    if (folder / "checker.txt").is_file():
        print(f"- checker: {'back' if (folder / 'checker.md').is_file() else 'out'}")
    print("stage: say who is back and who is out. Never what a reply says, and never a grade before score.")
    return 0


def parser() -> Parser:
    top = Parser(prog="climb.py")
    sub = top.add_subparsers(dest="command", parser_class=Parser)
    sub.required = True
    voice = sub.add_parser("voice")
    voice.add_argument("--cap", type=int, default=4)
    voice.add_argument("--go", action="store_true")
    voice.add_argument("--metric", action="store_true")
    voice.set_defaults(run=cmd_voice)
    start = sub.add_parser("start")
    start.add_argument("--artifact", type=Path, required=True)
    start.add_argument("--properties", type=Path, required=True)
    start.add_argument("--intent", type=Path, required=True)
    start.add_argument("--dir", type=Path, required=True)
    start.add_argument("--cap", type=int, default=4)
    start.set_defaults(run=cmd_start)
    for name, run in (("brief", cmd_brief), ("check", cmd_check), ("score", cmd_score), ("board", cmd_board)):
        item = sub.add_parser(name)
        item.add_argument("--dir", type=Path, required=True)
        item.set_defaults(run=run)
    revise = sub.add_parser("revise")
    revise.add_argument("--dir", type=Path, required=True)
    revise.add_argument("--file", type=Path, required=True)
    revise.add_argument("--note", required=True)
    revise.set_defaults(run=cmd_revise)
    finish = sub.add_parser("finish")
    finish.add_argument("--dir", type=Path, required=True)
    finish.add_argument("--out", type=Path, required=True)
    finish.set_defaults(run=cmd_finish)
    mstart = sub.add_parser("metric-start")
    mstart.add_argument("--dir", type=Path, required=True)
    mstart.add_argument("--runs", type=int, default=5)
    mstart.add_argument("--direction", choices=("lower", "higher"), required=True)
    mstart.add_argument("--target", type=float, required=True)
    mstart.add_argument("--attempts", type=int, default=3)
    mstart.add_argument("--cap", type=int, default=10)
    mstart.add_argument("--cwd", type=Path, required=True)
    mstart.add_argument("--measure", required=True)
    mstart.add_argument("--gate", required=True)
    mstart.add_argument("--frozen", default="")
    mstart.add_argument("--timeout", type=float, default=120)
    mstart.set_defaults(run=cmd_metric_start)
    mtry = sub.add_parser("metric-try")
    mtry.add_argument("--dir", type=Path, required=True)
    mtry.add_argument("--hypothesis", required=True)
    mtry.set_defaults(run=cmd_metric_try)
    return top


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command_ = argv[0] if argv else ""
    usage = USAGE.get(command_, "\n  ".join(USAGE.values()))
    try:
        args = parser().parse_args(argv)
        return args.run(args)
    except UsageError as error:
        print(f"climb: {error}\ncorrect command:\n  {usage}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
