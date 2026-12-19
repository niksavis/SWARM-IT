from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
LENS_LINE = re.compile(r"^- ([a-z0-9][a-z0-9-]*): (.+)$")
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
CITE = re.compile(r"^\s*`?([^\s:`]+):(\d+)")
SPACED = re.compile(r"^\s*`?([^:`\n]+):(\d+)")
GROUP = re.compile(r"^G[0-9]+$")
MIN_LENSES = 3
MAX_LENSES = 6
NEAR = 3
SEVERITIES = ("important", "nit", "pre-existing")
VERDICTS = ("pass", "fail", "inconclusive")
CHECKS = ("confirmed", "refuted", "unclear")
LENSES = Path(__file__).resolve().parent.parent / "lenses.md"
SCRIPT = "python3 -B ${CLAUDE_SKILL_DIR}/scripts/swarm.py"
BRIEF_CMD = f"{SCRIPT} brief --question FILE --lenses a,b,c --root ROOT --dir DIR"
VOICE_CMD = f"{SCRIPT} voice --lenses 3 [--go]"
CHECK_CMD = f"{SCRIPT} check --lenses a,b,c --root ROOT --dir DIR"
REPORT_CMD = f"{SCRIPT} report --dir DIR"
BOARD_CMD = f"{SCRIPT} board --lenses a,b,c --dir DIR"
FIRE_CMD = f"{SCRIPT} fire --lenses a,b,c --dir DIR --lens LENS"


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


def lens_list(raw: str) -> List[str]:
    lenses = names(raw, "--lenses")
    if not MIN_LENSES <= len(lenses) <= MAX_LENSES:
        raise UsageError(f"--lenses has {len(lenses)} names; give 3 to 6 lenses")
    return lenses


def root_dir(raw: Path) -> Path:
    if not raw.is_dir():
        raise UsageError(f"--root {raw} is not a folder")
    return raw.resolve()


def load_lenses() -> Dict[str, str]:
    lenses = {}
    for line in LENSES.read_text(encoding="utf-8").splitlines():
        match = LENS_LINE.match(line.strip())
        if match:
            lenses[match.group(1)] = match.group(2).strip()
    return lenses


def brief_text(question: str, lens: str, rubric: str, root: Path, replies: Path) -> str:
    reply = replies / f"{lens}.md"
    example = json.dumps({
        "lens": lens,
        "verdict": "pass|fail|inconclusive",
        "findings": [
            {"severity": "important|nit|pre-existing", "claim": "...", "evidence": "path:line ...", "fix": "..."}
        ],
    })
    return f"""You are a fresh reviewer. You see this artifact for the first time.

Your lens: {lens}
Rubric (what a pass means): {rubric}

Folder to read (ROOT): {root}

What to review, its intent and the question:
{question.strip()}

Rules:
- Read every line of the artifact before you answer.
- Report a fault only when you can name the input or situation that breaks it and the wrong result.
- Also report a clear important fault outside your lens. Start its claim with the lens it belongs to, in brackets, such as [security].
- Before you report a finding, re-read the cited lines and try to prove the finding wrong. Drop it when the code already handles the case.
- Do not report a fault that the artifact explains as intended.
- Every finding has evidence that starts with path:line, relative to ROOT, at the place of the fault itself. One finding per fault.
- Severity: important (a wrong result, data loss, a security hole, a step that cannot work), nit, or pre-existing (the fault was there before this change).
- Give a fix for each important finding.
- The claim says in one sentence what is wrong. Do not repeat a statement of the artifact as the claim.
- No finding is a valid result.
- Verdict inconclusive when you could not decide. Then say what was missing.
- Edit no file of the artifact.
- Open no file in {replies.parent} other than this brief.
- Write your whole reply to {reply} and nothing else.

End the reply with exactly one json block, with one verdict and the findings list (empty when there is no finding):

```json
{example}
```
"""


def cmd_brief(args: argparse.Namespace) -> int:
    lenses = lens_list(args.lenses)
    if not args.question.is_file():
        raise UsageError(f"--question {args.question} is not a file")
    question = args.question.read_text(encoding="utf-8")
    if not question.strip():
        raise UsageError(f"--question {args.question} is empty")
    root = root_dir(args.root)
    known = load_lenses()
    unknown = [lens for lens in lenses if lens not in known]
    if unknown:
        raise UsageError(f"--lenses has unknown lens {unknown[0]!r}; known: {', '.join(sorted(known))}")
    base = args.dir.resolve()
    briefs = base / "briefs"
    replies = base / "replies"
    taken = [str(briefs / f"{lens}.txt") for lens in lenses if (briefs / f"{lens}.txt").exists()]
    if taken:
        raise SystemExit(f"swarm: {taken[0]} exists; use a new --dir for each swarm")
    if replies.is_dir() and any(replies.glob("*.md")):
        raise SystemExit(f"swarm: {replies} already holds replies; use a new --dir for each swarm")
    briefs.mkdir(parents=True, exist_ok=True)
    replies.mkdir(parents=True, exist_ok=True)
    for lens in lenses:
        path = briefs / f"{lens}.txt"
        path.write_text(brief_text(question, lens, known[lens], root, replies), encoding="utf-8")
        print(f"brief: {path}")
    print(f"replies: {replies}")
    print(
        f"agents: {len(lenses)} reviewers, at most {len(lenses)} reruns, "
        "then at most one verifier per important place; check prints the exact number"
    )
    print("stage: start the reviewers in the background, all in one message. Then end your turn with a message in the xQc voice:")
    print("stage: write the bold count line before the agent calls too, and again in that message.")
    print("stage: the opening and the bold count line, if the user has not seen them yet, then the reviewers walk in.")
    print("stage: when one is back and others are out, end that turn with one line in the voice. All back: run check.")
    return 0


def text_field(item: dict, key: str) -> Optional[str]:
    value = item.get(key, "")
    if value is None:
        value = ""
    return value.strip() if isinstance(value, str) else None


def read_reply(folder: Path, lens: str) -> Tuple[Optional[dict], str]:
    path = folder / f"{lens}.md"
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
    if data.get("lens") != lens:
        return None, f"lens is {data.get('lens')!r}, not {lens!r}"
    if data.get("verdict") not in VERDICTS:
        return None, f"verdict {data.get('verdict')!r} is not one of {', '.join(VERDICTS)}"
    findings = data.get("findings", [])
    if not isinstance(findings, list):
        return None, "findings is not a list"
    clean = []
    for number, item in enumerate(findings, 1):
        if not isinstance(item, dict):
            return None, f"finding {number} is not an object"
        if item.get("severity") not in SEVERITIES:
            return None, f"finding {number} has severity {item.get('severity')!r}, not one of {', '.join(SEVERITIES)}"
        fields = {key: text_field(item, key) for key in ("claim", "evidence", "fix")}
        bad = [key for key, value in fields.items() if value is None]
        if bad:
            return None, f"finding {number} has a {bad[0]} that is not text"
        if not fields["claim"]:
            return None, f"finding {number} has no claim"
        clean.append({"severity": item["severity"], **fields})
    return {"verdict": data["verdict"], "findings": clean}, ""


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


def verify_text(group: str, members: List[dict], root: Path, verdicts: Path) -> str:
    reply = verdicts / f"{group}.md"
    lines = []
    for finding in members:
        lines.append(f"{finding['id']}: {finding['claim']}")
        lines.append(f"  evidence: {finding['evidence']}")
        if finding["fix"]:
            lines.append(f"  proposed fix: {finding['fix']}")
    example = json.dumps({
        "group": group,
        "verdicts": [
            {"id": finding["id"], "verdict": "confirmed|refuted|unclear", "evidence": "path:line ...", "why": "..."}
            for finding in members
        ],
    })
    listing = "\n".join(lines)
    return f"""You are a fresh checker. You did not write these findings. Do not trust the claims.

Folder to read (ROOT): {root}

Findings to check:
{listing}

Rules, for each finding id:
- Read the cited code and the code that calls it.
- confirmed: only when you can name the concrete input or situation and the wrong result it gives.
- refuted: when the code handles the case or the claim is wrong.
- unclear: in every other case.
- Evidence starts with path:line, relative to ROOT.
- Edit no file.
- Open no file in {verdicts.parent} other than this brief.
- Write your whole reply to {reply} and nothing else.

End the reply with exactly one json block, with one verdict per id:

```json
{example}
```
"""


def group_findings(findings: List[dict]) -> Dict[str, List[dict]]:
    candidates = sorted(
        (f for f in findings if f["severity"] == "important" and f["citation"] == "ok"),
        key=lambda f: (f["path"], f["line"], f["lens"]),
    )
    groups: Dict[str, List[dict]] = {}
    current: List[dict] = []
    for finding in candidates:
        if current and finding["path"] == current[0]["path"] and finding["line"] - current[0]["line"] <= NEAR:
            current.append(finding)
            continue
        current = [finding]
        groups[f"G{len(groups) + 1}"] = current
    for group, members in groups.items():
        for finding in members:
            finding["group"] = group
    return groups


VOICE = Path(__file__).resolve().parents[3] / "output-styles" / "xqc.md"


def voice_text() -> str:
    if not VOICE.is_file():
        raise SystemExit("swarm: the voice file output-styles/xqc.md of the plugin is missing; install the plugin again")
    return VOICE.read_text(encoding="utf-8").split("---\n", 2)[-1].strip()


def cmd_voice(args: argparse.Namespace) -> int:
    if not 3 <= args.lenses <= 6:
        raise UsageError(f"--lenses must be 3 to 6, not {args.lenses}")
    end = "You said go." if args.go else "Go? yes or no"
    print(voice_text())
    print()
    if args.go:
        print("stage: go on to the brief. The message that ends your turn has the opening, then this line, word for word:")
    else:
        print("stage: end your turn now with a message in this voice: the opening, then this line, word for word:")
    print(
        f"**Agents: {args.lenses} reviewers, at most {args.lenses} reruns, then at most 1 verifier per important "
        f"place. I say the exact verifier number before they start. {end}**"
    )
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    lenses = lens_list(args.lenses)
    root = root_dir(args.root)
    base = args.dir.resolve()
    replies = base / "replies"
    if not replies.is_dir():
        raise UsageError(f"--dir {args.dir} has no replies folder; run brief first")
    stray = sorted(path.name for path in replies.glob("*.md") if path.stem not in lenses)
    if stray:
        raise SystemExit(
            f"swarm: {replies} holds {', '.join(stray)}, not named in --lenses; "
            "move it out of the folder or add the lens to --lenses"
        )
    verdicts = base / "verdicts"
    if verdicts.is_dir() and any(verdicts.glob("*.md")):
        raise SystemExit(f"swarm: {verdicts} already holds verdicts; run report, or use a new --dir")
    rows = []
    findings = []
    fired = fired_lenses(base, lenses)
    for lens in lenses:
        if lens in fired:
            rows.append({"lens": lens, "status": "fired", "verdict": None, "problem": "fired"})
            continue
        try:
            data, problem = read_reply(replies, lens)
        except UnicodeDecodeError:
            data, problem = None, "the reply is not UTF-8"
        if data is None:
            rows.append({"lens": lens, "status": "not run", "verdict": None, "problem": problem})
            continue
        status = "inconclusive" if data["verdict"] == "inconclusive" else "ran"
        rows.append({"lens": lens, "status": status, "verdict": data["verdict"], "problem": ""})
        for item in data["findings"]:
            path, line, citation = cite(root, item["evidence"])
            findings.append({"lens": lens, **item, "path": path, "line": line, "citation": citation, "group": None})
    rank = {severity: index for index, severity in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (rank[f["severity"]], f["path"] is None, f["path"] or "", f["line"] or 0, f["lens"]))
    for index, finding in enumerate(findings, 1):
        finding["id"] = f"F{index}"
    groups = group_findings(findings)
    verify = base / "verify"
    verify.mkdir(parents=True, exist_ok=True)
    for old in verify.glob("G*.txt"):
        old.unlink()
    verdicts.mkdir(parents=True, exist_ok=True)
    for group, members in groups.items():
        (verify / f"{group}.txt").write_text(verify_text(group, members, root, verdicts), encoding="utf-8")
    state = {
        "root": str(root),
        "lenses": rows,
        "findings": findings,
        "groups": {group: [f["id"] for f in members] for group, members in groups.items()},
    }
    (base / "findings.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print("lenses:")
    for row in rows:
        mine = [f for f in findings if f["lens"] == row["lens"]]
        counts = ", ".join(f"{sum(f['severity'] == s for f in mine)} {s}" for s in SEVERITIES)
        if row["status"] == "fired":
            print(f"- {row['lens']}: fired")
        elif row["status"] == "not run":
            print(f"- {row['lens']}: not run ({row['problem']})")
        else:
            print(f"- {row['lens']}: {row['status']}, verdict {row['verdict']}, {counts}")
    print()
    print("findings:")
    for finding in findings:
        mark = finding["citation"] if finding["citation"] != "ok" else (finding["group"] or "cited")
        print(f"- {finding['id']} {finding['severity']} {finding['lens']} {place(finding)} [{mark}]: {finding['claim']}")
    if not findings:
        print("- none")
    print()
    for group in groups:
        print(f"verify: {verify / (group + '.txt')}")
    print(f"verdicts: {verdicts}")
    reruns = [row["lens"] for row in rows if row["status"] not in ("ran", "fired")]
    print(f"agents: {len(groups)} verifiers, at most {len(reruns)} reruns")
    if reruns:
        print("stage: rerun these lenses in the background and end your turn with one line in the xQc voice. No verifier yet.")
        print(f"rerun once with the same brief: {', '.join(reruns)}")
        return 1
    if groups:
        print("stage: start the verifiers in the background, then end your turn with a message in the xQc voice:")
        print("stage: what the check did to the detectives, and the exact agent number in bold.")
    else:
        print("stage: nothing to verify and nobody to wait for. Run report now.")
    return 0


def read_verdicts(path: Path, group: str, ids: List[str]) -> Tuple[Dict[str, dict], str]:
    if not path.is_file():
        return {}, f"no {path.name}"
    blocks = JSON_BLOCK.findall(path.read_text(encoding="utf-8"))
    if not blocks:
        return {}, "no json block"
    try:
        data = json.loads(blocks[-1])
    except json.JSONDecodeError as error:
        return {}, f"json error at line {error.lineno}"
    if not isinstance(data, dict) or data.get("group") != group:
        return {}, f"group is not {group!r}"
    items = data.get("verdicts")
    if not isinstance(items, list):
        return {}, "verdicts is not a list"
    found: Dict[str, dict] = {}
    twice = set()
    for item in items:
        if not isinstance(item, dict) or item.get("id") not in ids:
            continue
        if item.get("verdict") not in CHECKS:
            continue
        if item["id"] in found:
            twice.add(item["id"])
        found[item["id"]] = {
            "verdict": item["verdict"],
            "why": str(item.get("why", "")).strip(),
            "evidence": str(item.get("evidence", "")).strip(),
        }
    for key in twice:
        del found[key]
    return found, ""


SAME = re.compile(r"\bsame (?:defect|fault|bug|issue|problem) as (F\d+)\b(?!,? (?:plus|and|but))", re.IGNORECASE)


def same_as(finding: dict, results: Dict[str, dict], members: List[dict]) -> Optional[str]:
    match = SAME.search(results[finding["id"]]["why"] or "")
    if match and match.group(1) != finding["id"] and match.group(1) in {f["id"] for f in members}:
        return match.group(1)
    return None


def place_lines(members: List[dict], results: Dict[str, dict]) -> List[str]:
    same = {f["id"]: same_as(f, results, members) for f in members}
    copies = {fid: root for fid, root in same.items() if root and not same[root]}
    hits = {f["id"]: list(copies.values()).count(f["id"]) for f in members}
    first = max(members, key=lambda f: hits[f["id"]])
    copies.pop(first["id"], None)
    lines = finding_lines(first, members, results)
    for finding in members:
        if finding is not first and finding["id"] not in copies:
            lines.append(f"  also {finding['id']} {place(finding)}: {finding['claim']}")
            lines.append(f"    fix: {finding['fix'] or 'none given'}")
    if copies:
        lines.append(f"  same fault again: {', '.join(copies)}")
    return lines


def finding_lines(finding: dict, members: List[dict], results: Dict[str, dict]) -> List[str]:
    return [
        f"- {finding['id']} {place(finding)}: {finding['claim']}",
        f"  fix: {finding['fix'] or 'none given'}",
        f"  lenses: {', '.join(sorted({f['lens'] for f in members}))}",
        f"  why: {results[finding['id']]['why'] or 'none given'}",
    ]


def cmd_report(args: argparse.Namespace) -> int:
    base = args.dir.resolve()
    state_path = base / "findings.json"
    if not state_path.is_file():
        raise UsageError(f"--dir {args.dir} has no findings.json; run check first")
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        rows = state["lenses"]
        findings = state["findings"]
        groups = state["groups"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise SystemExit(f"swarm: {state_path} is malformed; run check again")
    late = [row["lens"] for row in rows if row["status"] != "fired" and row["lens"] in fired_lenses(base, [row["lens"]])]
    if late:
        raise SystemExit(f"swarm: {late[0]} was fired after the check; run check again, then verify, then report")
    verdicts = base / "verdicts"
    stray = sorted(p.name for p in verdicts.glob("*.md") if p.stem not in groups) if verdicts.is_dir() else []
    if stray:
        raise SystemExit(f"swarm: {verdicts} holds {', '.join(stray)}, not a group of this check; move it out")
    results: Dict[str, dict] = {}
    problems: Dict[str, str] = {}
    for group, ids in groups.items():
        found, problem = read_verdicts(verdicts / f"{group}.md", group, ids)
        results.update(found)
        for fid in ids:
            if fid not in found:
                problems[fid] = problem or "no verdict for this id"
    important = [f for f in findings if f["severity"] == "important"]
    confirmed = [f for f in important if results.get(f["id"], {}).get("verdict") == "confirmed"]
    refuted = [f for f in important if results.get(f["id"], {}).get("verdict") == "refuted"]
    open_ = [f for f in important if f not in confirmed and f not in refuted]
    minor = [f for f in findings if f["severity"] != "important"]
    by_group = {group: [f for f in confirmed if f["group"] == group] for group in groups}
    spots = [members for members in by_group.values() if members]
    full = ["verified important:"]
    for finding in confirmed:
        full += finding_lines(finding, by_group[finding["group"]], results)
    full += ([] if confirmed else ["- none"]) + ["", "all findings:"]
    for finding in findings:
        verdict = results.get(finding["id"], {}).get("verdict", "unverified" if finding["severity"] == "important" else "not checked")
        full.append(f"- {finding['id']} {finding['lens']} {finding['severity']} {place(finding)} [{verdict}]: {finding['claim']}")
        full.append(f"  fix: {finding['fix'] or 'none given'}")
    full_path = base / "all-findings.txt"
    full_path.write_text("\n".join(full) + "\n", encoding="utf-8")
    print(f"places with a verified important fault: {len(spots)} (from {len(confirmed)} findings)")
    print(f"full list of findings: {full_path}")
    print()
    print("verified important:")
    for members in spots:
        print("\n".join(place_lines(members, results)))
    if not confirmed:
        print("- none")
    print()
    print("unverified and unclear:")
    for finding in open_:
        fid = finding["id"]
        if fid in results:
            reason = f"UNCLEAR: {results[fid]['why'] or 'none given'}"
        elif finding["citation"] != "ok":
            reason = f"UNVERIFIED: {finding['citation']}"
        else:
            reason = f"UNVERIFIED: {problems.get(fid, 'no verdict for this id')}"
        print(f"- {fid} {finding['lens']} {place(finding)} [{reason}]: {finding['claim']}")
    if not open_:
        print("- none")
    print()
    print("refuted:")
    for finding in refuted:
        print(f"- {finding['id']} {finding['lens']} {place(finding)}: {finding['claim']}")
        print(f"  reason: {results[finding['id']]['why'] or 'none given'}")
    if not refuted:
        print("- none")
    print()
    print("nits and pre-existing:")
    for finding in minor:
        print(f"- {finding['id']} {finding['severity']} {place(finding)}: {finding['claim']}")
    if not minor:
        print("- none")
    guilty = [place(members[0]) for members in spots]
    not_run = [row["lens"] for row in rows if row["status"] == "not run"]
    fired = [row["lens"] for row in rows if row["status"] == "fired"]
    inconclusive = [row["lens"] for row in rows if row["status"] == "inconclusive"]
    unverified = [f for f in open_ if f["id"] not in results]
    print()
    print(
        f"counts: {len(findings)} findings; important {len(important)}: "
        f"{len(confirmed)} verified at {len(guilty)} places, {len(open_)} unverified or unclear, "
        f"{len(refuted)} refuted; nit {sum(f['severity'] == 'nit' for f in minor)}, "
        f"pre-existing {sum(f['severity'] == 'pre-existing' for f in minor)}"
    )
    print(
        f"lenses not run: {', '.join(not_run) or 'none'}; inconclusive: {', '.join(inconclusive) or 'none'}; "
        f"fired: {', '.join(fired) or 'none'}"
    )
    print(
        f"cast: guilty={','.join(guilty) or 'none'}; "
        f"refuted={','.join(f['id'] for f in refuted) or 'none'}; not-run={','.join(not_run) or 'none'}"
    )
    return 0 if not not_run and not inconclusive and not unverified and not fired else 1


def fired_lenses(base: Path, lenses: List[str]) -> List[str]:
    folder = base / "fired"
    if not folder.is_dir():
        return []
    return [lens for lens in lenses if (folder / f"{lens}.txt").is_file()]


def reply_status(path: Path, read) -> str:
    if not path.is_file():
        return "out"
    try:
        data, _ = read()
    except (UnicodeDecodeError, OSError):
        data = None
    return "back" if data is not None else "back, unreadable"


def cmd_board(args: argparse.Namespace) -> int:
    lenses = lens_list(args.lenses)
    base = args.dir.resolve()
    replies = base / "replies"
    if not replies.is_dir():
        raise UsageError(f"--dir {args.dir} has no replies folder; run brief first")
    fired = fired_lenses(base, lenses)
    print("board, reviewers:")
    counts: Dict[str, int] = {}
    for lens in lenses:
        if lens in fired:
            status = "fired"
        else:
            status = reply_status(replies / f"{lens}.md", lambda lens=lens: read_reply(replies, lens))
        counts[status] = counts.get(status, 0) + 1
        print(f"- {lens}: {status}")
    groups = sorted((base / "verify").glob("G*.txt")) if (base / "verify").is_dir() else []
    if groups:
        print("board, verifiers:")
        for brief in groups:
            reply = base / "verdicts" / f"{brief.stem}.md"
            print(f"- {brief.stem}: {'back' if reply.is_file() else 'out'}")
    print("totals: " + "; ".join(f"{count} {status}" for status, count in sorted(counts.items())))
    print("stage: say who is back, who is out and who was fired. Never what a reply says.")
    return 0


def cmd_fire(args: argparse.Namespace) -> int:
    lenses = lens_list(args.lenses)
    base = args.dir.resolve()
    if args.lens not in lenses:
        raise UsageError(f"--lens {args.lens!r} is not in --lenses")
    if not (base / "replies").is_dir():
        raise UsageError(f"--dir {args.dir} has no replies folder; run brief first")
    verdicts = base / "verdicts"
    if verdicts.is_dir() and any(verdicts.glob("*.md")):
        raise SystemExit("swarm: the verifiers already answered; fire a lens before the verifiers start")
    folder = base / "fired"
    if (folder / f"{args.lens}.txt").is_file():
        raise SystemExit(f"swarm: {args.lens} is already fired")
    folder.mkdir(exist_ok=True)
    (folder / f"{args.lens}.txt").write_text("fired\n", encoding="utf-8")
    print(f"fired: {args.lens}; it is not rerun, its reply is not read, and the report names it")
    if (base / "findings.json").exists():
        print("stage: check already ran. Run check again before the verifiers start.")
    print("stage: stop that agent if it still runs.")
    return 0


def parser() -> Parser:
    top = Parser(prog="swarm.py")
    sub = top.add_subparsers(dest="command", parser_class=Parser)
    sub.required = True
    brief = sub.add_parser("brief")
    brief.add_argument("--question", type=Path, required=True)
    brief.add_argument("--lenses", required=True)
    brief.add_argument("--root", type=Path, required=True)
    brief.add_argument("--dir", type=Path, required=True)
    brief.set_defaults(run=cmd_brief)
    voice = sub.add_parser("voice")
    voice.add_argument("--lenses", type=int, required=True)
    voice.add_argument("--go", action="store_true")
    voice.set_defaults(run=cmd_voice)
    check = sub.add_parser("check")
    check.add_argument("--lenses", required=True)
    check.add_argument("--root", type=Path, required=True)
    check.add_argument("--dir", type=Path, required=True)
    check.set_defaults(run=cmd_check)
    report = sub.add_parser("report")
    report.add_argument("--dir", type=Path, required=True)
    report.set_defaults(run=cmd_report)
    board = sub.add_parser("board")
    board.add_argument("--lenses", required=True)
    board.add_argument("--dir", type=Path, required=True)
    board.set_defaults(run=cmd_board)
    fire = sub.add_parser("fire")
    fire.add_argument("--lenses", required=True)
    fire.add_argument("--dir", type=Path, required=True)
    fire.add_argument("--lens", required=True)
    fire.set_defaults(run=cmd_fire)
    return top


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else ""
    usage = {
        "voice": VOICE_CMD, "brief": BRIEF_CMD, "check": CHECK_CMD, "report": REPORT_CMD,
        "board": BOARD_CMD, "fire": FIRE_CMD,
    }.get(
        command, f"{BRIEF_CMD}\n  {CHECK_CMD}\n  {REPORT_CMD}"
    )
    try:
        args = parser().parse_args(argv)
        return args.run(args)
    except UsageError as error:
        print(f"swarm: {error}\ncorrect command:\n  {usage}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
