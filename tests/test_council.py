import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "council" / "scripts" / "council.py"
SPEC = importlib.util.spec_from_file_location("council", SCRIPT)
council = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(council)

VOTERS = "user,safety,skeptic"
QUESTION = "Pick the storage for the cache.\nlocal means one disk, shared means one service.\nFact: the cache holds 2 GB.\nConstraint: no new paid service.\n"


def vote(lens, label, reason="the facts support it", counter="it may cost more"):
    data = {"lens": lens, "vote": label, "reason": reason, "strongest_counter": counter, "findings": []}
    return f"My reply.\n\n```json\n{json.dumps(data)}\n```\n"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = council.main(argv)
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 1
            err.write(str(exit_.code))
    return code, out.getvalue(), err.getvalue()


class VoiceTest(unittest.TestCase):
    def test_prints_the_voice_and_the_exact_count(self):
        code, out, _ = run(["voice", "--voters", "5"])
        self.assertEqual(code, 0)
        self.assertIn("# xQc, live", out)
        self.assertIn("stage: end your turn now", out)
        self.assertIn("**Agents: 5 voters, at most 5 reruns", out)
        self.assertTrue(out.strip().endswith("Go? yes or no**"))

    def test_go_keeps_the_count_and_does_not_ask(self):
        code, out, _ = run(["voice", "--voters", "3", "--go"])
        self.assertEqual(code, 0)
        self.assertIn("**Agents: 3 voters, at most 3 reruns", out)
        self.assertTrue(out.strip().endswith("You said go.**"))

    def test_bad_count_names_the_command(self):
        code, out, err = run(["voice", "--voters", "4"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("voice --voters 3", err)


class TallyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.dir / f"{name}.md").write_text(text, encoding="utf-8")

    def tally(self, voters=VOTERS, options="local,shared"):
        return run(["tally", "--voters", voters, "--options", options, "--dir", str(self.dir)])

    def test_missing_vote_no_majority(self):
        self.write("user", vote("user", "local"))
        self.write("safety", vote("safety", "shared"))
        code, out, _ = self.tally()
        self.assertEqual(code, 2)
        self.assertIn("skeptic: not counted (no skeptic.md)", out)
        self.assertIn("decision: none", out)
        self.assertTrue(out.strip().endswith("cast: winner=none; lost=none; not-run=skeptic"))

    def test_missing_vote_still_majority(self):
        self.write("user", vote("user", "local"))
        self.write("safety", vote("safety", "local"))
        code, out, _ = self.tally()
        self.assertEqual(code, 0)
        self.assertIn("- local: 2 of 3 (user, safety)", out)
        self.assertIn("decision: local", out)
        self.assertIn("dissent (skeptic): not counted", out)
        self.assertTrue(out.strip().endswith("cast: winner=local; lost=shared; not-run=skeptic"))

    def test_two_voters_refused(self):
        code, _, err = self.tally(voters="user,safety")
        self.assertEqual(code, 1)
        self.assertIn("--voters has 2 names", err)
        self.assertIn("council.py tally --voters", err)

    def test_unknown_label(self):
        self.write("user", vote("user", "cloud"))
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "shared"))
        code, out, _ = self.tally()
        self.assertEqual(code, 2)
        self.assertIn("user: not counted (vote 'cloud' is not one of local, shared)", out)

    def test_missing_reason(self):
        self.write("user", vote("user", "local", reason=""))
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "shared"))
        code, out, _ = self.tally()
        self.assertEqual(code, 2)
        self.assertIn("user: not counted (reason is empty or missing)", out)
        self.assertIn("- local: 1 of 3 (safety)", out)

    def test_wrong_lens(self):
        self.write("user", vote("safety", "local"))
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "local"))
        code, out, _ = self.tally()
        self.assertEqual(code, 0)
        self.assertIn("user: not counted (lens is 'safety', not 'user')", out)
        self.assertIn("- local: 2 of 3 (safety, skeptic)", out)

    def test_malformed_json(self):
        self.write("user", "Reply.\n\n```json\n{\"lens\": \"user\", \"vote\": \n```\n")
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "local"))
        code, out, _ = self.tally()
        self.assertEqual(code, 0)
        self.assertIn("user: not counted (json error", out)

    def test_stray_file(self):
        self.write("user", vote("user", "local"))
        self.write("notes", "a stray file")
        code, out, err = self.tally()
        self.assertEqual(code, 1)
        self.assertIn("notes.md, not named in --voters", err)
        self.assertEqual(out, "")

    def test_tie_on_three_options(self):
        self.write("user", vote("user", "a"))
        self.write("safety", vote("safety", "b"))
        self.write("skeptic", vote("skeptic", "c"))
        code, out, _ = self.tally(options="a,b,c")
        self.assertEqual(code, 2)
        self.assertIn("decision: none", out)
        self.assertIn("cast: winner=none; lost=none; not-run=none", out)

    def test_last_json_block_used(self):
        self.write("user", vote("user", "shared") + "\nChanged my mind.\n\n" + vote("user", "local"))
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "shared"))
        code, out, _ = self.tally()
        self.assertEqual(code, 0)
        self.assertIn("- local: 2 of 3 (user, safety)", out)

    def test_findings_optional(self):
        data = {"lens": "user", "vote": "local", "reason": "fast"}
        self.write("user", f"```json\n{json.dumps(data)}\n```\n")
        self.write("safety", vote("safety", "local"))
        self.write("skeptic", vote("skeptic", "local"))
        code, out, _ = self.tally()
        self.assertEqual(code, 0)
        self.assertIn("- user: none given", out)


class BriefTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.question = self.root / "question.txt"
        self.question.write_text(QUESTION, encoding="utf-8")
        self.dir = self.root / "council"

    def tearDown(self):
        self.tmp.cleanup()

    def brief(self, voters=VOTERS, options="local,shared,hybrid"):
        return run([
            "brief", "--question", str(self.question), "--options", options,
            "--voters", voters, "--dir", str(self.dir),
        ])

    def labels(self, stance):
        text = (self.dir / "briefs" / f"{stance}.txt").read_text(encoding="utf-8")
        block = text.split("copied exactly):\n", 1)[1].split("\n\n", 1)[0]
        return [line[2:] for line in block.splitlines()]

    def test_writes_briefs(self):
        code, out, _ = self.brief()
        self.assertEqual(code, 0)
        self.assertIn("agents: 3 voters, at most 3 reruns", out)
        self.assertTrue((self.dir / "votes").is_dir())
        text = (self.dir / "briefs" / "user.txt").read_text(encoding="utf-8")
        self.assertIn(QUESTION.strip(), text)
        self.assertIn(str((self.dir / "votes" / "user.md").resolve()), text)
        self.assertIn('"lens": "user"', text)

    def test_rotation(self):
        self.brief()
        firsts = [self.labels(stance)[0] for stance in VOTERS.split(",")]
        self.assertEqual(firsts, ["local", "shared", "hybrid"])
        for stance in VOTERS.split(","):
            self.assertEqual(sorted(self.labels(stance)), ["hybrid", "local", "shared"])

    def test_no_other_voter_named(self):
        self.brief()
        stances = VOTERS.split(",")
        for stance in stances:
            text = (self.dir / "briefs" / f"{stance}.txt").read_text(encoding="utf-8")
            for other in stances:
                if other != stance:
                    self.assertNotIn(other, text)

    def test_unknown_stance(self):
        code, _, err = self.brief(voters="user,safety,wizard")
        self.assertEqual(code, 1)
        self.assertIn("unknown stance 'wizard'", err)
        self.assertFalse(self.dir.exists())

    def test_overwrite_refused(self):
        self.assertEqual(self.brief()[0], 0)
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("exists; use a new --dir", err)

    def test_votes_present_refused(self):
        (self.dir / "votes").mkdir(parents=True)
        (self.dir / "votes" / "user.md").write_text("old vote", encoding="utf-8")
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("already holds votes", err)
        self.assertFalse((self.dir / "briefs").exists())


if __name__ == "__main__":
    unittest.main()
