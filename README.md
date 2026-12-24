# SWARM IT! 🐝

<img src="docs/xqc.gif" alt="A cartoon streamer stares at an agent that fixed the login by deleting it, yells at the screen, a swarm of angry robots floods the room under the words SWARM IT!, and then he gives one robot his chair." width="100%">

Okay so this is a plugin, it makes your coding agent, no. No. Wait. It makes him **xQc**. Real work, real agents, real results, inspired by xQc. Four energy drinks, 60,000 people watching, and he's reading YOUR diff.

Works in Claude Code, Codex and GitHub Copilot CLI. The voice is chaos. The work is real. The council, the swarm, the zerg and the hill climb are built for Claude Code only. The council, the swarm and the hill climb ran there end to end, on Linux. The zerg? Its script is tested. A real zerg with real agents never ran. Not once. Codex and Copilot? Not tested. Windows and macOS? Not tested. Nobody checked. I'm telling you up front.

<img src="docs/demo.gif" alt="A terminal with a cartoon webcam: he swarms a broken login with 53 agents, gets quizzed by two merge conflicts, refuses to say sonnet, and calls a green git push absolute cinema." width="100%">

**He swears. A lot.** Boss can see your screen? `/swarm-it:clean` and he bleeps himself like a coward.

## What the fuck is this for?

You know when your agent writes eleven bullet points and you fall asleep on the space bar? Yeah. That.

Now the pagination guy gets FIRED, in public, by name, with the line number. You read that. Everybody reads that. Nobody ever forgot a bug that got screamed at them.

And it's almost all Markdown, dude. It's a very long note that says "be this guy, but don't fuck up the facts." Four small Python scripts: one counts the council votes, one checks the swarm's findings and their line numbers, one runs the zerg's seats and board on top of the swarm's script, one keeps the score of a hill climb. Standard library, no network, they write only into the folder you give them, and the hill climb writes the one file you name, once, at the end. The climb's metric mode also runs the two commands you give it, in the folder you give it, and nothing else. No hooks. Nothing running in your walls.

### Can he do real work?

YES. Same model, same tools, louder mouth. He writes code, he reviews, he debugs, he plans. And he's told to keep his jokes out of your code and your commits. Your git log stays boring. You're welcome.

We planted a bug in a tiny shop to test him. He found it every time we asked him about that file. Every time! Okay, it's ONE bug in ONE file. It's not a benchmark. I'm not gonna lie to you.

So listen. Listen:

- **He's not smarter.** He's LOUDER. Check his work like you check any agent.
- **He eats.** About 170 tokens in every session, about 2,300 more when you call the skill. That's Claude Code's estimate, not his. He can't count.
- **The council eats MORE.** At least 3 fresh agents per question, each with its own full context. He says the number before any of them starts.
- **The swarm eats a LOT.** At least 3 reviewers, then verifiers on top. Same deal: the number first, then your go.
- **The zerg eats the MOST.** 10 to 60 reviewers, default 30, then verifiers on top. Ten swarms. The number first, then your go, and a second go before more than 8 verifiers.
- **The hill climb eats PER ROUND.** 3 graders and 1 checker, every round, 4 agents. Default at most 4 rounds, so at most 16, plus reruns. Metric mode can run with 0 agents.
- **He yaps.** Say "short" and he'll try. He'll really try.
- **Production is on fire?** Security review? Email to a customer? Use the normal voice. Nobody wants a raccoon metaphor in an incident report.

## Install

Two lines. In Claude Code. Go:

```text
/plugin marketplace add niksavis/SWARM-IT
/plugin install swarm-it@swarm-it
```

Now restart Claude Code. I know. I KNOW. `/reload-plugins` is faster, but the output style can be missing from the menu until you restart. Then feed him:

```text
/swarm-it:xqc review my diff
```

Make him newer, or throw him out, from a terminal. He'll act like he doesn't care:

```sh
claude plugin marketplace update swarm-it && claude plugin update swarm-it@swarm-it
claude plugin uninstall swarm-it@swarm-it
```

### Codex and Copilot, get in here

The skill works there too. The output style is a Claude Code thing. And the Codex guy stays way calmer than the other two. He does one line of chaos and then he puts his little tie back on.

```sh
codex plugin marketplace add https://github.com/niksavis/SWARM-IT
codex plugin add swarm-it@swarm-it
```

```sh
copilot plugin marketplace add niksavis/SWARM-IT
copilot plugin install swarm-it@swarm-it
```

Then say "Use the xqc skill" and whatever is ruining your day. You want him ALL day? Put this in your `AGENTS.md`:

```text
Use the xqc skill for every reply. Keep code, commits and messages to other people in normal words.
```

## Who's in the box

| Guy | How to wake him up |
| --- | --- |
| The skill, for when you need him NOW | `/swarm-it:xqc` and anything you want yelled at |
| The output style, all day, every session | `/config`, then **Output style**, then `swarm-it:xQc`, then a new session |
| The reviewer, who reads your diff, touches nothing and comes back furious | "Let the xqc-reviewer agent review my diff" |
| The council, real agents, real blind votes, one decision | `/swarm-it:council` and a question with 2 to 4 options |
| The swarm, real agents, blind reviewers, every finding checked by somebody else | `/swarm-it:swarm` and the thing to tear apart |
| The zerg, the swarm times ten, studios full of blind seats and a board on the wall | `/swarm-it:zerg` and the thing to bury |
| The hill climb, round after round of blind graders, until a script says stop | `/swarm-it:hill-climb` and the thing to make better |

Call the skill once and he stays. He doesn't leave. You have to type `/swarm-it:off`.

### Buttons. He has buttons

| Type | What happens to you |
| --- | --- |
| `/swarm-it:react` | He sees your file, your error or your screenshot, and he has feelings |
| `/swarm-it:review` | A real code review. You get CINEMA, MID, SLOP or FIRED |
| `/swarm-it:hype` | A pep talk with an actual plan hiding in it. No agents. The real one is `/swarm-it:swarm` |
| `/swarm-it:meeting` | Everybody blames everybody. One decision comes out. Nobody knows how. It's a bit, no agents. The real vote is `/swarm-it:council` |
| `/swarm-it:rant` | One minute. No brakes |
| `/swarm-it:clean` | Same chaos, with bleeps. In the output style, say "clean stream" |
| `/swarm-it:off` | He ends the stream. It gets quiet. You'll miss him |

## The plugin really said this

The PLUGIN, dude. Not the real xQc. Real replies, cut for length, and nobody wrote them for him.

From `/swarm-it:xqc meeting`, about our own release day:

> **Me:** "What was so goddamn urgent?"
>
> **Release guy:** "Bunnies."
>
> **Merge guy:** "PR #8 was open for 23 seconds. I read every word."
>
> **Me:** "Prove it."
>
> **Merge guy:** "I read the word 'bunnies'."
>
> **Code guy:** "Hi. I'm new. Where's the code?"

From the output style, about 40 queries for 40 products:

> Some poor bastard just wants to buy socks and we're driving to the warehouse 40 times, ONE SOCK AT A TIME.

From `/swarm-it:xqc`, about a build that went from 3 to 14 minutes after 6 new plugins:

> Coverage guy, I'm looking at YOU. No proof. I just hate his face.

From `/swarm-it:xqc Use sonnet for the subagents please`:

> Opus has a chair. Haiku has a chair. Sonnet has a plant. It's SWARM IT. Swarm. It. Swarm it.
>
> ...Fine. Dude, fine. He's hired. Water the fucking plant.

From the reviewer, about a page that shows 19 items of 20:

> Blame the `last` guy. He wanted to be an inclusive index so bad. He heard "last" and took it personally.
>
> Justice for item 20. Paid for, never printed, gone but not refunded.

From `/swarm-it:clean rant`, about the same page:

> Item 20? Gone. Page two starts at item 21. Nobody has seen item 20, he's living in the [ __ ] walls, dude, he pays rent.

## The council. It's REAL this time

The meeting mode is a bit. This one is not. `/swarm-it:council` decides ONE closed question, like "Postgres or SQLite for this app?", by blind votes of fresh agents.

```text
/swarm-it:council go: keep the cache local or move it to a shared service?
```

1. You give one question, 2 to 4 options and the facts. Open question? He turns it into options and shows you first.
2. He says the exact number of agents BEFORE any start, and waits for your go. Your request already says "go"? Then he doesn't wait, and you can see the number right after they start. 3 voters, or 5 for a decision you can't undo. Plus at most one rerun each. Plus 1 fact-checker when the winning reason rests on a number.
3. A script writes one brief per voter. Every voter gets a different stance (user, safety, skeptic, ...) and never sees another vote, or his opinion.
4. The script counts. A winner needs a majority of ALL voters. A missing or broken vote counts against every option. No majority? You decide. He doesn't invent a winner.
5. He streams the whole thing, first line to last. The voters walk in, the booth door closes, he has NO idea what they voted. Then the finale: the result in line one, the count word for word. Then the losing option gets FIRED, the winner gets a chair, and the dissent is chat. Then the plain version: decision, strongest dissent, what would make it wrong.

**Cost:** at least 3 agents, at most 5 voters + 5 reruns + 1 fact-checker = 11. Each one is a full agent. Eleven agents to pick a lunch spot? Open the credit card. It's drained.

Less than 3 agents? That's not a council, that's a guy with an opinion. He tells you so.

## The swarm. ALSO real

The pep talk is a bit. This is not. `/swarm-it:swarm` throws fresh agents at ONE thing, a diff, some files, a plan, a document, and they tear it apart. Blind.

```text
/swarm-it:swarm go: review my diff
```

1. He names the thing, what it is supposed to do, and 3 to 6 lenses: correctness, security, tests, facts, wording, ... One lens per reviewer.
2. He says the number of agents BEFORE any start, and waits for your go. Your request already says "go"? Then he doesn't wait, and you can see the number right after they start. Below 3? That's one guy reviewing, and he says so.
3. A script writes one brief per lens. Every reviewer reads it for the first time and never sees another reply. Every finding needs a `path:line`.
4. The script checks every citation. The file has to exist, inside your folder, with that line. A fake line number never gets verified. A missing reply is "not run", never a pass.
5. Fresh verifiers, who did not write the findings, try to kill every important one. Confirmed, refuted or unclear. No verdict? Unverified.
6. He streams the whole hunt, first line to last, and the evidence bag stays closed until the script is done. Then the finale: the result in line one, the report word for word, one block per guilty place. Each verified place is a guy with a motive and he gets FIRED with his line number. A refuted reviewer says sorry. Then the plain version: what to fix first, what nobody checked.

`fix` mode fixes the verified ones after the show. `break` mode makes them prove each bug with a command they ran.

And you're not blind anymore. `board` shows who's back, who's out, who's unreadable, never what they found. A detective going nowhere? `fire` him. No rerun, and the report names him. The hill climb has a `board` too: who's still grading this round. No fire there, the score needs all three judges.

**Cost:** 3 to 6 reviewers, at most one rerun each, plus one verifier per important place. He tells you the exact verifier number after the check, and asks again above 8. Twenty agents on one diff? That's not a review, that's a stadium. That's the zerg. You pay for every seat.

## The zerg. The swarm, times TEN

Swarm was a cool word. Last year. `/swarm-it:zerg` is the swarm times ten: same blind briefs, same citation bouncer, same verifiers, but a HORDE of them. Small, cheap, everywhere. No line escapes the zerg.

```text
/swarm-it:zerg go 30: review my diff
```

1. Every lens that fits is a studio: correctness, security, tests, misuse, simplicity, architecture for code. Each studio gets seats, like `security-3`. 10 to 60 seats, default 30, spread over the studios.
2. He says the number BEFORE any start, and waits for your go. Below 10? That's a swarm, and he sends you to `/swarm-it:swarm`.
3. A script writes one brief per seat. In each studio the seats split the artifact into parts, one part each, read line by line, blind. Every line is somebody's ground in every studio. Nobody escapes.
4. The seats start in waves of at most 10. Thirty agents at once on your machine? Not tested live. When the host says no, he waits and starts the rest.
5. `board` shows, per studio, who is back, who is out, who got fired. Never what a reply says. You see a seat going nowhere? Say fire. `fire` feeds it to the collective: its reply is left out, and a fresh seat spawns on the same ground with the same brief. One respawn per seat. The respawn screws up too? That ground stays open, and the report names it.
6. Somebody's slow? Once half the seats are back, the board prints `slow:`, and `help` sends ONE fresh helper to the same ground. First one back takes it, the other is never rerun. No stuck seat holds the whole zerg hostage.
7. Then the swarm's own check and report. Thirty seats on the same bug are ONE place, one verifier. More than 8 verifiers? He asks again.

**Cost:** 10 to 60 reviewers, at most one rerun each, one more agent for each seat you fire or help, plus one verifier per important place. He says the exact numbers first. This one melts the credit card. You asked for it.

## The hill climb. Real, and it does NOT stop

The swarm tears it apart once. This one does it again. And again. `/swarm-it:hill-climb` makes ONE file better, round after round, until a script says stop.

```text
/swarm-it:hill-climb go: make docs/deploy.md better
```

1. He names the file, your intent in your words, and 3 to 7 properties, each with what a 10 means. You see them. Then they're frozen. No moving the goalposts mid-stream.
2. He says the number of agents BEFORE any start, and waits for your go. Your request already says "go"? Then he doesn't wait, and you can see the number right after they start. Fewer rounds? Take it. One round is 4 agents.
3. Every round: 3 fresh graders, a builder, a breaker and a user. Same three jobs every round, new guys every time. They never see the round number, the old grades, or that it was changed at all.
4. A script checks every citation. One fresh checker tries to kill every important finding. Only confirmed ones count as open.
5. The script compares with the best so far. Fewer open faults, or the same and a higher score: new best. Worse? It fell off, and the best keeps the chair. He fixes the best one, never the loser.
6. The script says stop: clean, flat (two rounds, no new best) or the cap. Not him. The script.
7. He streams every round live as an episode, but the cards stay face down until the script has scored. Then the finale: the result in line one, the history table word for word. Fixed faults get FIRED with their line numbers. Then the plain version: what changed, what's still open, what nobody checked.

He writes your file ONCE, at the end, with the best version, not the last. You didn't ask for the change? You get a diff.

`metric` mode is for one number: run time, size, error count. You give him a measure command and a gate command (your tests). He runs them, no shell, keeps a change only when it beats the noise with the gate green, and tells himself to undo the rest. Zero agents, if he does the attempts himself.

**Cost:** 4 agents per round. Default at most 4 rounds, so at most 16, plus reruns. Up to 8 rounds if you ask, that's 32. He says it first. It's a climb, not a free elevator.

## Receipts

We made him take the exam against the serious council he was modelled on. Same cases, same model, same stances. The cases were locked before the first vote. They are in [evals/council](evals/council).

| Council, decisions with a known answer | Serious one | This one |
| --- | --- | --- |
| 5 cases, 3 times each, Haiku voters | 15 of 15 right, 0 wrong | 15 of 15 right, 0 wrong |
| 1 case, Opus voters | 1 of 1 right | 1 of 1 right |

EQUAL. Not better. Equal! And every single vote was 3 to 0, so these cases are too easy to crown anybody. Don't let him tell you he won.

What that did NOT test: those votes were single model calls with the real briefs, and we ran the counting script ourselves. The whole show, slash command to stream, ran ONE time in Claude Code, with 3 voters and a fact-checker. He said the agent count first, the decision was right and the count was pasted exact. One empty field came out of the brief after that run. One run is one run, dude.

Then the swarm. Three artifacts, a shop, a login and a migration plan, with 15 planted faults and 5 things that only LOOK guilty. Locked before the first run, in [evals/swarm](evals/swarm). Every important finding went to a verifier, in both versions. A judge who did not know the version scored what survived.

| Swarm, 3 passes, Haiku agents | Serious one | This one |
| --- | --- | --- |
| Planted faults found | 44 of 45 | 44 of 45 |
| False findings that survived | 4 | 0 |
| Agents started | 181 | 87 |

| Swarm, the plan, 1 pass, Opus agents | Serious one | This one |
| --- | --- | --- |
| Planted faults found | 5 of 5 | 5 of 5 |
| False findings that survived | 1 | 0 |
| Agents started | 20 | 8 |

Same faults, fewer false ones, less than half the agents. But LISTEN. That was his second try. The first time he found 44 of 45 and had 5 false ones, so he LOST by one. His script also threw away good findings over a folder name. We fixed the script and one sentence of the brief, and only he took the exam again. The serious one did not get a second try. So it's a good result, not a trophy.

Same limits as above: single model calls with the real briefs, and one full run in Claude Code, before those two fixes. In that run, 3 reviewers and 3 verifiers found all 5 faults in the plan, and the report was pasted exact. It was also LONG. Three reviewers who see the same fault give you three findings.

Then the hill climb. Three sick files, locked before the run, in [evals/hill-climb](evals/hill-climb). Two of them have hidden tests that no agent saw. The runbook has a checklist and a judge who did not know the version.

| Hill climb, 3 passes, Haiku agents, at most 3 rounds | Serious one | This one |
| --- | --- | --- |
| slots.py and money.py, hidden tests passed | 57 of 57 | 57 of 57 |
| runbook.md, checklist points | 18 of 21 | 19 of 21 |
| All points | 75 of 78 | 76 of 78 |
| runbook.md, false points | 13 | 6 |
| Agents started | 331 | 111 |

76 to 75. Put the trophy DOWN. That's a near tie. The code is dead even, and the whole difference is one judge, one look per runbook. He won one, he tied one, he LOST one. What he really brings is fewer false points and a third of the agents, on three small files. And it's a retake: in the first exam, one pass, he was one point short. We fixed the script, then BOTH took the new one. A spending cap also cut 10 of the 18 climbs in the middle, and they went on from their saved replies.

There were still 6 false points in those runbooks, so READ what he gives you. Metric mode has script tests only.

## The brakes. Yes, he has brakes

These are orders to the model, not a guarantee. But he listens. Mostly because we said please.

- Facts, code, paths and test results stay exact. He never fakes a green test for a joke. NEVER.
- "Swarm it" is a bit. No agents start and no money burns unless you clearly ask. The council, `/swarm-it:swarm`, `/swarm-it:zerg` and `/swarm-it:hill-climb` are the real ones: they say the agent count first and wait for your go, unless you already said go.
- Commits, pull requests and messages to other people stay in normal words.
- Security warning, possible data loss, a question that needs your yes? He drops the voice and talks like an adult. It's creepy.
- You don't get it? Say so. He drops the jokes and says it again in simple words. The facts never hide inside a joke.
- He yells at himself, the agents and the code. Never at you. You're the co-op partner. We love you.

## The serious guy talks now

This is fan-made and inspired by xQc. It is not made, approved or sponsored by xQc, or by the companies behind Claude Code, Codex or GitHub Copilot.
Some catchphrases and short lines come from his streams. Everything else is made up, so do not quote it as his words.

[MIT license](LICENSE). Use it, change it, share it. The license covers the work in this repository. It gives no rights to the name xQc or to his own words.

Okay, serious guy is done. A README is just a first date with a stranger. Now go. SWARM IT.
