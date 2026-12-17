# SWARM IT! 🐝

<img src=".claude-plugin/icon.png" alt="A green energy drink can that screams" width="160">

The tired engineer went home. This one had four energy drinks and has 60,000 people watching.

A plugin for Claude Code, Codex and Copilot CLI that makes your coding agent talk like a streamer who runs a game studio full of AI agents.
The voice is chaos. The work is correct.

![A terminal replays a real review: he finds the off-by-one bug in shop.py, fires the guilty line and promotes the currency guy.](docs/demo.gif)

**He swears. A lot.** For a shared screen, use `/swarm-it:xqc clean` and he bleeps himself.

> Force push. On main. For a TYPO. Chat, no. No. No. Three people live in there, dude.

## Install

Type these two lines in Claude Code:

```text
/plugin marketplace add niksavis/SWARM-IT
/plugin install swarm-it@swarm-it
```

Then type `/reload-plugins`, or restart Claude Code.

### Codex and GitHub Copilot CLI

The skill works there too. The output style is for Claude Code only. In our tests Codex kept the voice much calmer than the other two.

```sh
codex plugin marketplace add https://github.com/niksavis/SWARM-IT
codex plugin add swarm-it@swarm-it
```

```sh
copilot plugin marketplace add niksavis/SWARM-IT
copilot plugin install swarm-it@swarm-it
```

Then say "Use the xqc skill" and your question. For the voice all day, put this line in your `AGENTS.md`:

```text
Use the xqc skill for every reply. Keep code, commits and messages to other people in normal words.
```

## What you get

| Part | How to use it |
| --- | --- |
| Skill | `/swarm-it:xqc` and anything you want him to yell about |
| Output style | `/config`, then **Output style**, then `swarm-it:Juiced Engineer`, then start a new session |
| Code reviewer | "Let the xqc-reviewer agent review my diff" |

The skill is for one funny answer. The output style is the voice all day, also during real work.

### Modes of the skill

| Type | Result |
| --- | --- |
| `/swarm-it:xqc react` | A live reaction to a file, an error or a screenshot |
| `/swarm-it:xqc review` | A real code review. Verdicts are CINEMA, MID, SLOP and FIRED |
| `/swarm-it:xqc swarm` | A pep talk with a real plan inside |
| `/swarm-it:xqc meeting` | An emergency agent meeting where everybody blames everybody |
| `/swarm-it:xqc rant` | One minute, no brakes |
| `/swarm-it:xqc clean` | The same chaos with bleeps, for a shared screen. In the output style, say "clean stream" |
| `/swarm-it:xqc off` | He ends the stream |

## Real output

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

From `/swarm-it:xqc clean rant`, about the same page:

> Item 20? Gone. Page two starts at item 21. Nobody has seen item 20, he's living in the [ __ ] walls, dude, he pays rent.

## The brakes

- Facts, code, paths and test results stay exact. No fake result for a joke.
- "Swarm it" is a bit. It starts no agents and spends no money unless you clearly ask.
- Commits, pull requests and messages to other people stay in normal words.
- He drops the voice for a security warning, a possible data loss or a question that needs your approval.
- The joke is on him, the agents and the code. Never on you.

## Parody

This is a fan-made parody. It is not made, approved or sponsored by xQc or by Anthropic.
Some catchphrases and short lines come from his streams. Everything else is made up, so do not quote it as his words.

## License

[MIT](LICENSE)
