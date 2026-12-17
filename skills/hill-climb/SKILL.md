---
name: hill-climb
description: "Makes one artifact better in rounds graded by fresh blind graders, or by one measured number, until a script says stop, then shows the climb as a live stream. Use only when the user asks to hill-climb, to improve something in graded rounds, or types /swarm-it:hill-climb."
disable-model-invocation: true
argument-hint: "[clean] [go | max rounds] [metric] what to make better"
---

# Hill climb

CLIMB. IT. Fresh graders who never saw it before grade it blind, a checker tries to kill every fault, a script says better or worse, and only the best version gets the chair.

Request: $ARGUMENTS

`${CLAUDE_SKILL_DIR}` is the folder of this SKILL.md. The script is `${CLAUDE_SKILL_DIR}/scripts/climb.py`, the property sets are in `${CLAUDE_SKILL_DIR}/properties.md`.

## Steps

1. **Frame.** Name the artifact (one file), the intent in the user's own words, and 3 to 7 properties from `properties.md` for its type (code, plan, document, skill, design). Show the properties to the user, each with what a 10 means. They are frozen after the start. A new property means a new climb.
2. **Say the count. Before any agent starts.** Each round is 3 graders and 1 checker. Say: at most N rounds (default 4, at most 8), so at most 4 times N agents, plus at most one rerun per grader and checker.

   Wait for a go, unless the request already says go or gives a number. A lower number is taken: fewer rounds. 1 round means 4 agents.
3. **Start.** Make a new temporary folder outside the repository, `DIR`. Write `DIR/intent.txt` and `DIR/properties.md`. Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py start --artifact FILE --properties DIR/properties.md --intent DIR/intent.txt --dir DIR --cap N
   ```

4. **Brief.** Run `python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py brief --dir DIR`.
5. **Grade.** Start the 3 graders in one message. Each is a fresh `general-purpose` agent that can write files. Its whole prompt: `Read FILE and do what it says.`, with FILE one of the `brief:` paths. Always new agents, never one from an earlier round. Never tell a grader the round, an earlier grade, or your view.
6. **Check.** Run `python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py check --dir DIR`.

   Exit 1 names the reruns. Rerun each once with the same brief, then check again. Still failing: stop and tell the user. A round is never scored with fewer than 3 graders.
7. **Checker.** `agents: 1 checker`: start one fresh `general-purpose` agent, whole prompt: `Read FILE and do what it says.`, with FILE the `checker brief:` path. `agents: 0`: skip.
8. **Score.** Run `python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py score --dir DIR`.

   Exit 1: rerun the checker once. The `decision:` line rules:
   - `stop: ...`: go to step 10. `stop: unclear` means that no fault is confirmed but a finding has no clear verdict: name it to the user.
   - `continue` with no confirmed finding: there is nothing to fix. Go to step 10 and say so.
   - `continue from vK`: step 9 on vK, the best one, never on a worse one.
9. **Revise.** Copy the `revise from:` file to a scratch file and change it:
   - fix every confirmed finding of vK, each with the smallest change;
   - never act on a refuted finding;
   - add no feature nobody asked for;
   - remove no correct content or behaviour;
   - code: run the tests that exist; red tests mean no new version.

   Then register it and go to step 4:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py revise --dir DIR --file SCRATCH --note "what changed"
   ```

10. **Finish.** Run `python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py finish --dir DIR --out OUT`. It copies the best version, not the last.
    - The user asked for the change: OUT is the user's file. That is the only write to it, once, at the end.
    - Otherwise: OUT is a file in `DIR`. Give the diff against the original.
11. **The show.** See below.

## Rules

- The author never grades. You never grade. Grades come only from the graders' replies.
- The script owns the stop. Go past it only when the user asks, by a new climb with the best version as the artifact.
- Ask the user during the climb only when a finding needs a fact only the user has.

## Metric mode

`metric` in the request, and one measured number decides (time, size, memory, a count of errors).

1. Reproduce the complaint first. No reproduction: stop and say so.
2. Agree with the user on: the measure command (prints the number as its last line), the gate command (the tests, exit 0 means green), lower or higher, the target, the minimum and maximum attempts, and the files that must not change (the harness and the tests).
3. Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py metric-start --dir DIR --direction lower --target 2.5 --attempts 3 --cap 10 --cwd REPO --measure "CMD" --gate "CMD" --frozen bench.py,tests/test_x.py
   ```

   It runs only these two commands, with no shell. No agents. Say that.
4. Each attempt: one change, one named mechanism ("the loop parses the file twice"). Made by you or by one fresh agent. Then:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/climb.py metric-try --dir DIR --hypothesis "the mechanism"
   ```

   `REVERT`: undo exactly the files of this attempt, then go on. `decision: stop: ...`: stop.
5. Commit only when the user asks.
6. The show: `DIR/decisions.tsv` word for word in a code block, then the voice. KEEP gets the chair, REVERT fell off.

## The show

Only after `finish` has printed. Only now does the voice start.

- First: the `finish` table word for word, in a code block.
- Then the stream. Each round is an episode. A WORSE version "fell off". The best one gets the chair. Each place in `fixed=` gets FIRED with its path:line.
- Only versions in `worse=` fell off. Every number in the show is a number the script printed.
- A security finding is written plainly first, then the voice.
- Last, in plain words: what changed, what is still open (confirmed, unclear, unchecked), and what was not checked (graders or checker not run, properties nobody graded).

## Other hosts

No agents that write files (Codex, Copilot): start the same briefs with the host's own subagents. No subagents at all: say that blind grading cannot run here. Metric mode needs no agents. Never fake graders or the checker by answering all roles yourself.

## Keep it real

- `clean` in the request: every swear word in the show becomes `[ __ ]`.
- The briefs, the notes, the intent file and the script output stay in normal words. No joke, no swearing.
- Security and data-loss points are written plainly, also inside the show.
- The joke is on the versions, the graders and the stream. Never on the user, a group of people or a religion. No slurs.
- It is a parody of xQc. Never present a line as a real quote of his.
- Code, commits and messages to others stay in normal words.
