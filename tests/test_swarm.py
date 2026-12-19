import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "swarm" / "scripts" / "swarm.py"
SPEC = importlib.util.spec_from_file_location("swarm", SCRIPT)
swarm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(swarm)

LENSES = "correctness,security,tests"
QUESTION = "Review src/shop.py.\nIntent: show 20 items per page.\nQuestion: what is wrong with it?\n"
CODE = "".join(f"line {n}\n" for n in range(1, 21))


def finding(evidence, severity="important", claim="the page drops the last item", fix="use <= in the loop"):
    return {"severity": severity, "claim": claim, "evidence": evidence, "fix": fix}


def reply(lens, findings=(), verdict="fail"):
    data = {"lens": lens, "verdict": verdict, "findings": list(findings)}
    return f"My review.\n\n```json\n{json.dumps(data)}\n```\n"


def verdicts(group, items):
    data = {"group": group, "verdicts": [
        {"id": fid, "verdict": verdict, "evidence": "src/shop.py:3", "why": f"why {fid}"} for fid, verdict in items
    ]}
    return f"Checked.\n\n```json\n{json.dumps(data)}\n```\n"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = swarm.main(argv)
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 1
            err.write(str(exit_.code))
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name)
        self.root = self.top / "repo"
        (self.root / "src").mkdir(parents=True)
        (self.root / "src" / "shop.py").write_text(CODE, encoding="utf-8")
        (self.root / "src" / "util.py").write_text(CODE, encoding="utf-8")
        self.question = self.top / "question.txt"
        self.question.write_text(QUESTION, encoding="utf-8")
        self.dir = self.top / "swarm"

    def tearDown(self):
        self.tmp.cleanup()

    def brief(self, lenses=LENSES, root=None):
        return run([
            "brief", "--question", str(self.question), "--lenses", lenses,
            "--root", str(root or self.root), "--dir", str(self.dir),
        ])

    def write(self, lens, text):
        folder = self.dir / "replies"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{lens}.md").write_text(text, encoding="utf-8")

    def check(self, lenses=LENSES):
        return run(["check", "--lenses", lenses, "--root", str(self.root), "--dir", str(self.dir)])

    def report(self):
        return run(["report", "--dir", str(self.dir)])

    def state(self):
        return json.loads((self.dir / "findings.json").read_text(encoding="utf-8"))

    def verdict(self, group, items):
        (self.dir / "verdicts" / f"{group}.md").write_text(verdicts(group, items), encoding="utf-8")


class VoiceTest(unittest.TestCase):
    def test_prints_the_voice_and_the_exact_count(self):
        code, out, _ = run(["voice", "--lenses", "4"])
        self.assertEqual(code, 0)
        self.assertIn("# xQc, live", out)
        self.assertIn("stage: end your turn now", out)
        self.assertIn("**Agents: 4 reviewers, at most 4 reruns", out)
        self.assertTrue(out.strip().endswith("Go? yes or no**"))

    def test_go_keeps_the_count_and_does_not_ask(self):
        code, out, _ = run(["voice", "--lenses", "3", "--go"])
        self.assertEqual(code, 0)
        self.assertIn("**Agents: 3 reviewers, at most 3 reruns", out)
        self.assertTrue(out.strip().endswith("You said go.**"))

    def test_bad_count_names_the_command(self):
        code, out, err = run(["voice", "--lenses", "9"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("voice --lenses 3", err)


class BriefTest(Base):
    def test_writes_briefs(self):
        code, out, _ = self.brief()
        self.assertEqual(code, 0)
        self.assertTrue((self.dir / "replies").is_dir())
        self.assertIn("agents: 3 reviewers, at most 3 reruns, then at most one verifier per important place", out)
        text = (self.dir / "briefs" / "security.txt").read_text(encoding="utf-8")
        self.assertIn(QUESTION.strip(), text)
        self.assertIn(str(self.root.resolve()), text)
        self.assertIn(str((self.dir / "replies" / "security.md").resolve()), text)
        self.assertIn('"lens": "security"', text)
        self.assertIn("path escape", text)
        self.assertIn("No finding is a valid result.", text)

    def test_no_other_lens_named(self):
        self.brief()
        text = (self.dir / "briefs" / "tests.txt").read_text(encoding="utf-8")
        self.assertNotIn("correctness", text)

    def test_too_few_lenses(self):
        code, _, err = self.brief(lenses="correctness,security")
        self.assertEqual(code, 1)
        self.assertIn("--lenses has 2 names; give 3 to 6 lenses", err)
        self.assertIn("swarm.py brief --question", err)

    def test_too_many_lenses(self):
        code, _, err = self.brief(lenses="correctness,security,tests,misuse,simplicity,facts,spec")
        self.assertEqual(code, 1)
        self.assertIn("--lenses has 7 names", err)

    def test_unknown_lens(self):
        code, _, err = self.brief(lenses="correctness,security,vibes")
        self.assertEqual(code, 1)
        self.assertIn("unknown lens 'vibes'", err)
        self.assertFalse(self.dir.exists())

    def test_bad_name_and_duplicate(self):
        self.assertIn("lowercase letters", self.brief(lenses="Correctness,security,tests")[2])
        self.assertIn("names one entry twice", self.brief(lenses="tests,security,tests")[2])

    def test_missing_question_and_root(self):
        self.question.unlink()
        self.assertIn("is not a file", self.brief()[2])
        self.question.write_text("  \n", encoding="utf-8")
        self.assertIn("is empty", self.brief()[2])
        self.question.write_text(QUESTION, encoding="utf-8")
        self.assertIn("is not a folder", self.brief(root=self.top / "nope")[2])

    def test_overwrite_refused(self):
        self.assertEqual(self.brief()[0], 0)
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("exists; use a new --dir", err)

    def test_replies_present_refused(self):
        self.write("tests", "old reply")
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("already holds replies", err)
        self.assertFalse((self.dir / "briefs").exists())

    def test_every_lens_in_file_loads(self):
        known = swarm.load_lenses()
        expected = {"correctness", "security", "tests", "misuse", "simplicity", "architecture",
                    "facts", "spec", "feasibility", "recovery", "wording", "ux"}
        self.assertEqual(set(known), expected)


class CheckTest(Base):
    def setUp(self):
        super().setUp()
        self.brief()

    def all_pass(self):
        for lens in LENSES.split(","):
            self.write(lens, reply(lens, verdict="pass"))

    def test_clean_pass(self):
        self.all_pass()
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("- security: ran, verdict pass, 0 important, 0 nit, 0 pre-existing", out)
        self.assertIn("agents: 0 verifiers, at most 0 reruns", out)
        self.assertIn("Run report now", out)
        self.assertNotIn("start the verifiers", out)

    def test_missing_reply_not_run(self):
        self.write("correctness", reply("correctness", verdict="pass"))
        self.write("security", reply("security", verdict="pass"))
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("- tests: not run (no tests.md)", out)
        self.assertIn("rerun once with the same brief: tests", out)
        self.assertIn("agents: 0 verifiers, at most 1 reruns", out)
        self.assertIn("No verifier yet", out)
        self.assertNotIn("start the verifiers", out)

    def test_malformed_replies_not_run(self):
        self.write("correctness", "no block at all")
        self.write("security", reply("tests", verdict="pass"))
        self.write("tests", "```json\n{\"lens\": \"tests\", \n```\n")
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("correctness: not run (no json block)", out)
        self.assertIn("security: not run (lens is 'tests', not 'security')", out)
        self.assertIn("tests: not run (json error", out)

    def test_unknown_severity_and_verdict(self):
        self.write("correctness", reply("correctness", [finding("src/shop.py:3", severity="huge")]))
        self.write("security", reply("security", verdict="great"))
        self.write("tests", reply("tests", verdict="pass"))
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("correctness: not run (finding 1 has severity 'huge'", out)
        self.assertIn("security: not run (verdict 'great' is not one of pass, fail, inconclusive)", out)

    def test_stray_reply_refused(self):
        self.all_pass()
        self.write("notes", "a stray file")
        code, out, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("notes.md, not named in --lenses", err)
        self.assertEqual(out, "")

    def test_check_before_brief(self):
        code, _, err = run(["check", "--lenses", LENSES, "--root", str(self.root), "--dir", str(self.top / "empty")])
        self.assertEqual(code, 1)
        self.assertIn("has no replies folder", err)
        self.assertIn("swarm.py check --lenses", err)

    def cited(self, evidence):
        self.write("correctness", reply("correctness", [finding(evidence)]))
        self.write("security", reply("security", verdict="pass"))
        self.write("tests", reply("tests", verdict="pass"))
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        return self.state()["findings"][0], out

    def test_good_citation(self):
        item, out = self.cited("src/shop.py:3 the loop uses <")
        self.assertEqual((item["path"], item["line"], item["citation"], item["group"]), ("src/shop.py", 3, "ok", "G1"))
        self.assertIn("- F1 important correctness src/shop.py:3 [G1]", out)
        self.assertIn("agents: 1 verifiers, at most 0 reruns", out)
        self.assertTrue((self.dir / "verify" / "G1.txt").is_file())

    def test_file_name_with_a_space(self):
        (self.root / "deploy guide.md").write_text("one\ntwo\n", encoding="utf-8")
        item, _ = self.cited("deploy guide.md:2")
        self.assertEqual(item["citation"], "ok")
        self.assertEqual(item["path"], "deploy guide.md")

    def test_uncited(self):
        item, out = self.cited("the loop is wrong")
        self.assertEqual(item["citation"], "UNCITED")
        self.assertIsNone(item["group"])
        self.assertIn("agents: 0 verifiers", out)

    def test_dotdot_escape(self):
        item, _ = self.cited("src/../../question.txt:1")
        self.assertEqual(item["citation"], "BAD-CITATION: the path uses ..")
        self.assertIsNone(item["group"])

    def test_absolute_outside(self):
        item, _ = self.cited(f"{self.question}:1")
        self.assertEqual(item["citation"], "BAD-CITATION: the path is outside ROOT")

    def test_absolute_inside(self):
        item, _ = self.cited(f"{self.root.resolve() / 'src' / 'shop.py'}:2")
        self.assertEqual((item["path"], item["citation"]), ("src/shop.py", "ok"))

    def test_symlink_escape(self):
        os.symlink(self.question, self.root / "link.txt")
        item, _ = self.cited("link.txt:1")
        self.assertEqual(item["citation"], "BAD-CITATION: the path is outside ROOT")

    def test_path_from_a_folder_above_root(self):
        folder = self.root.resolve()
        for prefix in (folder.name, f"{folder.parent.name}/{folder.name}"):
            item, _ = self.cited(f"{prefix}/src/shop.py:2")
            self.assertEqual((item["path"], item["line"], item["citation"]), ("src/shop.py", 2, "ok"))

    def test_path_from_another_folder(self):
        item, _ = self.cited("elsewhere/src/shop.py:2")
        self.assertEqual(item["citation"], "BAD-CITATION: no such file")

    def test_missing_file(self):
        item, _ = self.cited("src/gone.py:1")
        self.assertEqual(item["citation"], "BAD-CITATION: no such file")

    def test_line_out_of_range(self):
        item, _ = self.cited("src/shop.py:21")
        self.assertEqual(item["citation"], "BAD-CITATION: the file has 20 lines")
        item, _ = self.cited("src/shop.py:0")
        self.assertEqual(item["citation"], "BAD-CITATION: the file has 20 lines")

    def test_ids_and_grouping(self):
        self.write("correctness", reply("correctness", [
            finding("src/util.py:9"), finding("src/shop.py:3"), finding("src/shop.py:10", severity="nit"),
        ]))
        self.write("security", reply("security", [finding("src/shop.py:6"), finding("src/shop.py:7")]))
        self.write("tests", reply("tests", [finding("src/shop.py:5"), finding("nowhere")]))
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        state = self.state()
        order = [(f["id"], f["severity"], f["path"], f["line"], f["lens"]) for f in state["findings"]]
        self.assertEqual(order, [
            ("F1", "important", "src/shop.py", 3, "correctness"),
            ("F2", "important", "src/shop.py", 5, "tests"),
            ("F3", "important", "src/shop.py", 6, "security"),
            ("F4", "important", "src/shop.py", 7, "security"),
            ("F5", "important", "src/util.py", 9, "correctness"),
            ("F6", "important", None, None, "tests"),
            ("F7", "nit", "src/shop.py", 10, "correctness"),
        ])
        self.assertEqual(state["groups"], {"G1": ["F1", "F2", "F3"], "G2": ["F4"], "G3": ["F5"]})
        self.assertIn("agents: 3 verifiers, at most 0 reruns", out)
        text = (self.dir / "verify" / "G1.txt").read_text(encoding="utf-8")
        self.assertIn("You are a fresh checker. You did not write these findings.", text)
        for fid in ("F1", "F2", "F3"):
            self.assertIn(f"{fid}: the page drops the last item", text)
        self.assertNotIn("F4", text)
        self.assertIn(str((self.dir / "verdicts" / "G1.md").resolve()), text)
        self.assertIn('"group": "G1"', text)

    def test_inconclusive_exit_1_with_briefs(self):
        self.write("correctness", reply("correctness", [finding("src/shop.py:3")]))
        self.write("security", reply("security", verdict="inconclusive"))
        self.write("tests", reply("tests", verdict="pass"))
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("- security: inconclusive, verdict inconclusive", out)
        self.assertIn("rerun once with the same brief: security", out)
        self.assertTrue((self.dir / "verify" / "G1.txt").is_file())

    def test_rerun_check_rewrites(self):
        self.write("correctness", reply("correctness", [finding("src/shop.py:3"), finding("src/util.py:3")]))
        self.write("security", reply("security", verdict="pass"))
        self.write("tests", reply("tests", verdict="pass"))
        self.check()
        self.assertTrue((self.dir / "verify" / "G2.txt").is_file())
        self.write("correctness", reply("correctness", [finding("src/shop.py:3")]))
        code, _, _ = self.check()
        self.assertEqual(code, 0)
        self.assertFalse((self.dir / "verify" / "G2.txt").exists())
        self.assertEqual(len(self.state()["findings"]), 1)

    def test_check_refused_with_verdicts(self):
        self.write("correctness", reply("correctness", [finding("src/shop.py:3")]))
        self.write("security", reply("security", verdict="pass"))
        self.write("tests", reply("tests", verdict="pass"))
        self.check()
        self.verdict("G1", [("F1", "confirmed")])
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("already holds verdicts", err)


class ReportTest(Base):
    def setUp(self):
        super().setUp()
        self.brief()
        self.write("correctness", reply("correctness", [
            finding("src/shop.py:3", claim="off by one", fix="use <="),
            finding("src/util.py:9", claim="divides by zero", fix="guard zero"),
            finding("src/shop.py:12", severity="nit", claim="long name"),
        ]))
        self.write("security", reply("security", [
            finding("src/shop.py:4", claim="[correctness] same off by one"),
            finding("src/util.py:99", claim="bad cite"),
        ]))
        self.write("tests", reply("tests", [finding("src/util.py:15", claim="no test", severity="pre-existing")]))
        code, _, _ = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(self.state()["groups"], {"G1": ["F1", "F2"], "G2": ["F3"]})

    def test_full_report(self):
        self.verdict("G1", [("F1", "confirmed"), ("F2", "confirmed")])
        self.verdict("G2", [("F3", "refuted")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("- F1 src/shop.py:3: off by one\n  fix: use <=\n  lenses: correctness, security\n  why: why F1", out)
        self.assertIn("  also F2 src/shop.py:4: [correctness] same off by one\n    fix: ", out)
        self.assertTrue(out.startswith("places with a verified important fault: 1 (from 2 findings)\n"))
        self.assertIn("- F4 security src/util.py:99 [UNVERIFIED: BAD-CITATION: the file has 20 lines]: bad cite", out)
        self.assertIn("refuted:\n- F3 correctness src/util.py:9: divides by zero\n  reason: why F3", out)
        self.assertIn("- F5 nit src/shop.py:12: long name", out)
        self.assertIn("- F6 pre-existing src/util.py:15: no test", out)
        self.assertIn("counts: 6 findings; important 4: 2 verified at 1 places, 1 unverified or unclear, 1 refuted", out)
        self.assertTrue(out.strip().endswith("cast: guilty=src/shop.py:3; refuted=F3; not-run=none"))
        sections = ["verified important:", "unverified and unclear:", "refuted:", "nits and pre-existing:", "counts:"]
        positions = [out.index(name) for name in sections]
        self.assertEqual(positions, sorted(positions))

    def test_one_block_per_place_and_no_finding_lost(self):
        self.write("security", reply("security", [
            finding("src/shop.py:4", claim="same off by one"),
            finding("src/shop.py:5", claim="takes a negative page"),
        ]))
        self.check()
        data = {"group": "G1", "verdicts": [
            {"id": "F1", "verdict": "confirmed", "evidence": "src/shop.py:3", "why": "Ran it."},
            {"id": "F2", "verdict": "confirmed", "evidence": "src/shop.py:3", "why": "Ran it. Same defect as F1."},
            {"id": "F3", "verdict": "confirmed", "evidence": "src/shop.py:5", "why": "Same defect as F1, plus the negative page."},
        ]}
        (self.dir / "verdicts" / "G1.md").write_text(f"```json\n{json.dumps(data)}\n```\n", encoding="utf-8")
        self.verdict("G2", [("F4", "confirmed")])
        code, out, _ = self.report()
        self.assertEqual(code, 0)
        section = out.split("verified important:\n")[1].split("\n\n")[0]
        self.assertEqual([line.split()[1:3] for line in section.splitlines() if line.startswith("- ")], [
            ["F1", "src/shop.py:3:"], ["F4", "src/util.py:9:"],
        ])
        self.assertIn("  also F3 src/shop.py:5: takes a negative page", section)
        self.assertIn("  same fault again: F2", section)
        path = Path(next(line for line in out.splitlines() if line.startswith("full list of findings: ")).split(": ", 1)[1])
        full = path.read_text(encoding="utf-8")
        for row in self.state()["findings"]:
            self.assertIn(f"- {row['id']} {row['lens']} {row['severity']}", full)

    def test_findings_that_name_each_other_stay(self):
        data = {"group": "G1", "verdicts": [
            {"id": "F1", "verdict": "confirmed", "evidence": "x", "why": "Same defect as F2."},
            {"id": "F2", "verdict": "confirmed", "evidence": "x", "why": "Same defect as F1."},
        ]}
        (self.dir / "verdicts" / "G1.md").write_text(f"```json\n{json.dumps(data)}\n```\n", encoding="utf-8")
        _, out, _ = self.report()
        self.assertIn("- F1 src/shop.py:3", out)
        self.assertIn("  also F2 src/shop.py:4", out)

    def test_bad_citation_never_verified(self):
        self.verdict("G1", [("F1", "confirmed"), ("F2", "confirmed"), ("F4", "confirmed")])
        self.verdict("G2", [("F3", "confirmed")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("[UNVERIFIED: BAD-CITATION", out)
        self.assertIn("guilty=src/shop.py:3,src/util.py:9;", out)

    def test_all_verdicts_exit_0(self):
        self.write("security", reply("security", [finding("src/shop.py:4", claim="same")]))
        self.check()
        self.verdict("G1", [("F1", "confirmed"), ("F2", "unclear")])
        self.verdict("G2", [("F3", "refuted")])
        code, out, _ = self.report()
        self.assertEqual(code, 0)
        self.assertIn("- F2 security src/shop.py:4 [UNCLEAR: why F2]: same", out)

    def test_missing_verdict_file_unverified(self):
        self.verdict("G1", [("F1", "confirmed"), ("F2", "confirmed")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("- F3 correctness src/util.py:9 [UNVERIFIED: no G2.md]: divides by zero", out)
        self.assertIn("refuted:\n- none", out)

    def test_missing_id_unverified(self):
        self.verdict("G1", [("F1", "confirmed")])
        self.verdict("G2", [("F3", "refuted")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("- F2 security src/shop.py:4 [UNVERIFIED: no verdict for this id]", out)

    def test_malformed_verdict_unverified(self):
        (self.dir / "verdicts" / "G1.md").write_text("```json\n{\"group\": \n```\n", encoding="utf-8")
        self.verdict("G2", [("F3", "refuted")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("F1 correctness src/shop.py:3 [UNVERIFIED: json error", out)
        self.assertIn("verified important:\n- none", out)

    def test_wrong_group_and_unknown_verdict(self):
        self.verdict("G1", [("F1", "maybe"), ("F2", "confirmed")])
        (self.dir / "verdicts" / "G2.md").write_text(verdicts("G1", [("F3", "refuted")]), encoding="utf-8")
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("F1 correctness src/shop.py:3 [UNVERIFIED: no verdict for this id]", out)
        self.assertIn("F3 correctness src/util.py:9 [UNVERIFIED: group is not 'G2']", out)

    def test_verdict_for_other_group_ignored(self):
        self.verdict("G1", [("F1", "confirmed"), ("F2", "confirmed"), ("F3", "confirmed")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("F3 correctness src/util.py:9 [UNVERIFIED: no G2.md]", out)

    def test_stray_verdict_refused(self):
        self.verdict("G9", [("F1", "confirmed")])
        code, _, err = self.report()
        self.assertEqual(code, 1)
        self.assertIn("G9.md, not a group of this check", err)

    def test_not_run_lens(self):
        (self.dir / "replies" / "tests.md").unlink()
        self.check()
        self.verdict("G1", [("F1", "confirmed"), ("F2", "confirmed")])
        self.verdict("G2", [("F3", "refuted")])
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        self.assertIn("lenses not run: tests; inconclusive: none", out)
        self.assertTrue(out.strip().endswith("not-run=tests"))

    def test_report_before_check(self):
        code, _, err = run(["report", "--dir", str(self.top / "empty")])
        self.assertEqual(code, 1)
        self.assertIn("has no findings.json; run check first", err)
        self.assertIn("swarm.py report --dir DIR", err)


class BoardAndFireTest(Base):
    def go(self):
        run(["brief", "--question", str(self.question), "--lenses", LENSES, "--root", str(self.root), "--dir", str(self.dir)])

    def test_board_shows_back_out_unreadable_and_fired_without_content(self):
        self.go()
        (self.dir / "replies" / "correctness.md").write_text(reply("correctness", [finding("src/shop.py:4")]), encoding="utf-8")
        (self.dir / "replies" / "security.md").write_bytes(b"\xff\xfe token check missing")
        run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "tests"])
        code, out, _ = run(["board", "--lenses", LENSES, "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertIn("- correctness: back", out)
        self.assertIn("- security: back, unreadable", out)
        self.assertIn("- tests: fired", out)
        self.assertNotIn("drops the last item", out)
        self.assertNotIn("token", out)
        self.assertIn("totals: 1 back; 1 back, unreadable; 1 fired", out)

    def test_fired_lens_is_not_rerun_and_the_report_names_it(self):
        self.go()
        for lens in ("correctness", "security"):
            (self.dir / "replies" / f"{lens}.md").write_text(reply(lens, [], verdict="pass"), encoding="utf-8")
        run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "tests"])
        code, out, _ = run(["check", "--lenses", LENSES, "--root", str(self.root), "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("- tests: fired", out)
        self.assertNotIn("rerun once", out)
        code, out, _ = run(["report", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("fired: tests", out)

    def test_fire_after_check_blocks_the_report(self):
        self.go()
        for lens in LENSES.split(","):
            (self.dir / "replies" / f"{lens}.md").write_text(reply(lens, [], verdict="pass"), encoding="utf-8")
        run(["check", "--lenses", LENSES, "--root", str(self.root), "--dir", str(self.dir)])
        code, out, _ = run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "security"])
        self.assertEqual(code, 0)
        self.assertIn("Run check again", out)
        code, _, err = run(["report", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("security was fired after the check", err)

    def test_fire_twice_and_unknown_lens_are_refused(self):
        self.go()
        run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "tests"])
        code, _, err = run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "tests"])
        self.assertEqual(code, 1)
        self.assertIn("already fired", err)
        code, _, err = run(["fire", "--lenses", LENSES, "--dir", str(self.dir), "--lens", "vibes"])
        self.assertEqual(code, 1)
        self.assertIn("not in --lenses", err)


if __name__ == "__main__":
    unittest.main()
