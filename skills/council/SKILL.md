---
name: council
description: "Decides one closed question by blind votes of fresh agents, then shows the result as a live stream. Use only when the user asks for a vote, a council or a panel decision, or types /swarm-it:council."
disable-model-invocation: true
argument-hint: "[clean] [go | 3 | 5] the question, with its options"
---

# Council

EMERGENCY. REAL. VOTE. Fresh agents vote blind, a script counts, and only then does the stream go live.

Request: $ARGUMENTS

`${CLAUDE_SKILL_DIR}` is the folder of this SKILL.md. The script is `${CLAUDE_SKILL_DIR}/scripts/council.py`, the stances are in `${CLAUDE_SKILL_DIR}/stances.md`.

## Steps

1. **One question.** One closed decision, 2 to 4 labels (lowercase letters, digits, hyphens), sourced facts and the fixed constraint.
   - Open question: get the options from the user, or turn it into sourced options first and show them to the user.
   - Two decisions: two councils.
2. **Say the count. Before any agent starts.** Say the exact number of agents:
   - 3 voters, or 5 when the decision is hard to undo;
   - plus at most one rerun per voter;
   - plus 1 fact-checker when the winning reason rests on a number or a root cause.

   Wait for a go, unless the request already says go or gives a number. A lower number is taken. 3 is the minimum. Below 3 there is no vote: give a normal answer and say that it is one opinion, not a council.
3. **Brief.** Make a new temporary folder outside the repository, `DIR`. Write `DIR/question.txt`: the decision in one sentence, what each label means, the sourced facts, the fixed constraint. Pick stances from `stances.md`. Run:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/council.py brief --question DIR/question.txt --options a,b --voters user,safety,skeptic --dir DIR
   ```

4. **Vote.** Start all voters in one message. Each is a fresh `general-purpose` agent that can write files. Its whole prompt: `Read DIR/briefs/STANCE.txt and do what it says.` Never tell a voter your own view or another vote.
5. **Tally.** Rerun once each voter that is not run. Then:

   ```sh
   python3 -B ${CLAUDE_SKILL_DIR}/scripts/council.py tally --voters user,safety,skeptic --options a,b --dir DIR/votes
   ```

   Exit 0: a decision. Exit 2: no majority, the user decides. Exit 1: fix the input the message names.
6. **Fact-check.** When the winning reason rests on a number or a root cause, a fresh agent that did not vote checks it. Refuted: say so, tell the count again, wait for a go, then vote again with the corrected facts in a new `DIR`.
7. **The show.** Only now does the voice start.
   - First: the tally output word for word, in a code block.
   - Then the stream. The stances are characters. The dissent is chat. The losing option gets FIRED. The winner gets a chair.
   - Only an option in `lost=` or a voter in `not-run=` can be fired. Firing never removes or changes a vote. Every number in the show is a number in the tally.
   - Last, in plain words: the decision, the strongest dissent, what would make the decision wrong, the voters not run.
   - No majority: say so. The user decides. No winner is invented.

## Other hosts

No agents that write files (Codex, Copilot): start the same briefs with the host's own subagents. No subagents at all: say that a blind vote cannot run here. Never fake voters by answering all roles yourself.

## Keep it real

- `clean` in the request: every swear word in the show becomes `[ __ ]`.
- The briefs, the question file and the tally stay in normal words. No joke, no swearing.
- Security and data-loss points are written plainly, also inside the show.
- The joke is on the stances, the options and the stream. Never on the user, a group of people or a religion. No slurs.
- It is a parody of xQc. Never present a line as a real quote of his.
- Code, commits and messages to others stay in normal words.
