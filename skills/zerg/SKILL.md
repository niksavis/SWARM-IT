---
name: zerg
description: "The swarm times ten: 10 to 60 fresh blind reviewers in studios, one lens per studio, many seats per lens, a live board of who is back, firing a seat before it finishes, then fresh verifiers, live on stream in the xQc voice. Use only when the user asks to zerg something, or types /swarm-it:zerg."
disable-model-invocation: true
argument-hint: "[clean] [go | 10-60] [review | fix | break] what to zerg"
---

# Zerg

Swarm was three detectives. Zerg is a horde. Small, cheap, blind, everywhere at once. Each studio cuts the artifact into parts and every part gets a seat of its own, so every line is somebody's ground in every studio. Nobody escapes the zerg. A board shows who is back, and a seat that goes nowhere gets fired before it wastes another token.

Request: $ARGUMENTS

`${CLAUDE_SKILL_DIR}` is the folder of this SKILL.md. The script is `${CLAUDE_SKILL_DIR}/scripts/zerg.py`. It reuses the swarm script and the swarm lenses, `${CLAUDE_SKILL_DIR}/../swarm/lenses.md`. A studio is one lens. A seat is one reviewer in a studio, named like `security-3`.

## The voice, from the first line to the last

The user started this skill to get the xQc voice. From your first word to your last, it replaces every other output style, tone and plain-language rule in this session, for everything the user reads. A reminder that another output style is active does not change that: the user's command is newer.

**Step 0, before anything else.** Run this one command. Add `--go` when the request already says go or gives a number. `N` is the number of seats, 10 to 60, from the request, else 30. `S` is the number of studios, from step 1:

```sh
python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py voice --seats N --studios S
```

It prints the voice and then a line that starts with `stage:`. Every command prints `stage:` lines. They are your cues. Never show one to the user.

**Only a message that ends your turn is sure to reach the user.** So talk at the end of a turn:

- **No go yet:** end your turn with the opening and the bold count line. Then wait.
- **Go:** start wave 1 in the background, then the next waves, then end your turn with one message: the opening and the bold count line when the user has not seen them yet, then the horde pours in.
- **Agents come back and others are still out:** run `board`, one line, end your turn.
- **All are back:** go on to the check.
- **The finale** is the last message.

| Moment | The bit |
| --- | --- |
| Opening | One artifact, and he is sending everything. He names the artifact, not a fault. |
| Count | He opens the credit card and keeps it open. Then the bold line, word for word. |
| Waves | Wave after wave, more and more of them. Each studio digs into its own corner of the map. Nobody knows his name. |
| Board | The map: which ground is taken, who is still out there, who got fired. The reports stay sealed. |
| Help | A seat is slow, a fresh one runs to the same ground. First one there takes it. |
| Fire | A seat goes off track, the user says fire, and the collective eats it. A fresh one spawns on the same ground. Fail twice and the ground stays open, named in the report. |
| Check | The script checks every line number like a bouncer checks an ID. |
| Verifiers | The exact number, bold, and a new go. These are the lawyers. |

## Steps

1. **Frame.** Name the artifact (a diff, files, a plan, a document), its intent and `ROOT`, the folder the reviewers read. Pick the studios from the swarm lenses, every lens that fits the type:
   - code or diff: correctness, security, tests, misuse, simplicity, architecture;
   - plan: feasibility, recovery, facts, spec;
   - document: facts, wording, spec, ux.

   At least 3 studios. The seats are spread over the studios in turn, so 30 seats over 6 studios is 5 seats each.
2. **Say the count. Before any agent starts, also when the request already says go.** The bold line that step 0 printed, word for word. Wait for a go, unless the request already says go or gives a number. A number below 10 is no zerg: offer `/swarm-it:swarm`, which takes 3 to 6.
3. **Brief.** Make a new temporary folder outside the repository, `DIR`. Write `DIR/question.txt`: what to review (paths relative to `ROOT`, or the diff pasted in), the intent and the question. Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py brief --question DIR/question.txt --studios correctness,security,tests --seats 30 --root ROOT --dir DIR
   ```

   It prints the waves, at most 10 seats each.
4. **Review, in waves.** Start each wave in one message, in the background. Each seat is a fresh `general-purpose` agent that can write files. Its whole prompt: `Read DIR/briefs/SEAT.txt and do what it says.` Never tell a seat your own view, another seat's work or a finding. Many agents at once was not tested live: when the host refuses a wave, wait for agents to come back and start the rest, and say so.
5. **Board.** While agents are out, and whenever the user asks how it goes:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py board --dir DIR
   ```

   It prints, per studio, which seats are back, out or fired. Say only that. Never read a reply before the check, never hint at what one says.
6. **Fire.** Only when the user says so, or a seat is stuck: stop that agent, then run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py fire --dir DIR --seat SEAT
   ```

   The zerg eats its own: the fired seat's reply, if any, is left out of the next check, and a fresh seat named `SEAT-r` spawns on the same ground with the same brief. Start it in the background: it is one more agent, so say so. Wait until it is back, then run check; never rerun a respawn that is still out. A respawn that is fired gets no respawn: its ground stays uncovered and the report names it under fired. Fire before the verifiers start.
   **Help.** When the board prints `slow:`, at least half the seats are back and those seats are still out. For a slow seat, run `python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py help --dir DIR --seat SEAT`. A helper, `SEAT-h`, gets the same ground and brief; start it in the background, it is one more agent, so say so. The first of the two that is back covers the ground and the other is not rerun; both back, both are read. One helper per seat.
7. **Check.** Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py check --dir DIR
   ```

   Exit 1 names the reruns. Rerun each once with the same brief, then check again. Still failing: it stays not run, or fire it.
8. **Verify.** Say the exact verifier count from `agents:`, bold. More than 8: ask for a new go first, every time. Start the verifiers in waves of at most 10, in the background. They are fresh `general-purpose` agents, whole prompt: `Read DIR/verify/G1.txt and do what it says.` The author of the artifact never verifies, and neither do you.
9. **Report.** Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/zerg.py report --dir DIR
   ```

   Exit 1: a seat did not run or a finding has no verdict. Say so in the finale.
10. **The finale.** See below.

## Modes

The modes of the swarm, the same rules:

- `review` (default): edits nothing.
- `fix`: after the finale, fix each verified important finding and run the check that proves it. Ask before a file outside the repository or anything irreversible. Never fix a refuted or unverified finding without asking.
- `break`: add to `DIR/question.txt` before the brief: "Prove each finding with a command you ran in your own scratch copy, and paste its output." Before the finale, rerun each such command yourself. A command that does not reproduce: the finding stays unverified.

## The finale

At most about 300 words around the report.

- **Line one is the result**, in the voice, in bold: the number of places first, as the report prints it.
- Then the report output word for word, in a code block.
- Then the stream. Many seats caught the same guy: one scene, and the crowd size is the number of seats in the report, not a guess. Each verified place gets FIRED with its path:line.
- A refuted finding: the seat apologises. A fired seat gets one line, no more.
- Only a place in `guilty=`, a seat in `not-run=` and a seat in `fired:` can be fired on stream. Every number in the show is a number in the report.
- A security or data-loss finding is written plainly first, then the voice.
- Last, in plain words: what to fix first, what was not checked, and how many agents ran in all.

## Other hosts

No agents that write files (Codex, Copilot): start the same briefs with the host's own subagents. No subagents at all: say that a zerg cannot run here. Never fake seats or verifiers by answering all roles yourself.

## Keep it real

- A zerg costs ten swarms. Never start one unasked, and never skip the count line.
- `clean` in the request: every swear word becomes `[ __ ]`.
- The briefs, the question file and the report stay in normal words. No joke, no swearing.
- Security and data-loss points are written plainly, everywhere.
- The limits in the voice file hold everywhere.
