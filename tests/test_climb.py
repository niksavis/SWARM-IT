import contextlib
import importlib.util
import io
import json
import re
import shlex
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "hill-climb" / "scripts" / "climb.py"
SPEC = importlib.util.spec_from_file_location("climb", SCRIPT)
climb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(climb)

PROPERTIES = "correctness: every input gives the right result\nclarity: a reader can act on every line\nsafety: no input causes data loss\n"
CODE = "".join(f"line {n}\n" for n in range(1, 21))
GRADERS = ("builder", "breaker", "user")


def finding(evidence="shop.py:3", severity="important", claim="the page drops the last item", fix="use <="):
    return {"severity": severity, "claim": claim, "evidence": evidence, "fix": fix}


def reply(grader, grades, findings=()):
    data = {"lens": grader, "grades": grades, "findings": list(findings)}
    return f"My grades.\n\n```json\n{json.dumps(data)}\n```\n"


def checker(items):
    data = {"verdicts": [
        {"id": fid, "verdict": verdict, "input": "page 2", "wrong_result": "item 20 missing", "why": f"why {fid}"}
        for fid, verdict in items
    ]}
    return f"Checked.\n\n```json\n{json.dumps(data)}\n```\n"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = climb.main(argv)
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 1
            err.write(str(exit_.code))
    return code, out.getvalue(), err.getvalue()


def grades(value):
    return {"correctness": value, "clarity": value, "safety": value}


class VoiceTest(unittest.TestCase):
    def test_prints_the_voice_and_the_exact_count(self):
        code, out, _ = run(["voice", "--cap", "3"])
        self.assertEqual(code, 0)
        self.assertIn("# xQc, live", out)
        self.assertIn("stage: end your turn", out)
        self.assertIn("**Agents: 4 per round, at most 3 rounds, so at most 12, plus at most one rerun each. Go? yes or no**", out)

    def test_go_keeps_the_count_and_does_not_ask(self):
        code, out, _ = run(["voice", "--cap", "1", "--go"])
        self.assertEqual(code, 0)
        self.assertIn("at most 1 round, so at most 4", out)
        self.assertTrue(out.strip().endswith("You said go.**"))

    def test_metric_mode_names_no_agents(self):
        code, out, _ = run(["voice", "--metric"])
        self.assertEqual(code, 0)
        self.assertIn("starts no agents", out)
        self.assertNotIn("**Agents:", out)

    def test_bad_cap_names_the_command(self):
        code, _, err = run(["voice", "--cap", "9"])
        self.assertEqual(code, 1)
        self.assertIn("voice [--cap N]", err)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name)
        self.artifact = self.top / "shop.py"
        self.artifact.write_text(CODE, encoding="utf-8")
        self.properties = self.top / "properties.md"
        self.properties.write_text(PROPERTIES, encoding="utf-8")
        self.intent = self.top / "intent.txt"
        self.intent.write_text("Show twenty items per page.\n", encoding="utf-8")
        self.dir = self.top / "climb"

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, cap="4", properties=None):
        return run([
            "start", "--artifact", str(self.artifact), "--properties", str(properties or self.properties),
            "--intent", str(self.intent), "--dir", str(self.dir), "--cap", cap,
        ])

    def state(self):
        return json.loads((self.dir / "climb.json").read_text(encoding="utf-8"))

    def folder(self):
        return self.dir / "copies" / self.state()["rounds"][-1]["folder"]

    def answer(self, value=9, findings=(), only=GRADERS):
        nit = [finding("shop.py:1", severity="nit", claim="a nit")] if value < 8 else []
        for grader in only:
            path = self.folder() / "replies" / f"{grader}.md"
            mine = (list(findings) or nit) if grader == "builder" else nit
            path.write_text(reply(grader, grades(value), mine), encoding="utf-8")

    def round(self, value=9, findings=(), verdicts=()):
        self.assertEqual(run(["brief", "--dir", str(self.dir)])[0], 0)
        self.answer(value, findings)
        code, out, err = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out + err)
        if verdicts:
            (self.folder() / "checker.md").write_text(checker(verdicts), encoding="utf-8")
        code, out, err = run(["score", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out + err)
        return out

    def revise(self, text, note="fix the loop"):
        path = self.top / "next.py"
        path.write_text(text, encoding="utf-8")
        return run(["revise", "--dir", str(self.dir), "--file", str(path), "--note", note])


class StartTest(Base):
    def test_copies_v1_and_prints_cost(self):
        code, out, _ = self.start(cap="3")
        self.assertEqual(code, 0)
        self.assertEqual((self.dir / "versions" / "v1" / "shop.py").read_text(encoding="utf-8"), CODE)
        self.assertIn("agents: 3 graders and 1 checker per round, at most 3 rounds, so at most 12, plus reruns", out)

    def test_reserved_artifact_name_refused(self):
        self.artifact = self.top / "checker.txt"
        self.artifact.write_text("text\n", encoding="utf-8")
        code, _, err = self.start()
        self.assertEqual(code, 1)
        self.assertIn("a name the script uses itself", err)

    def test_default_cap_is_four(self):
        _, out, _ = self.start(cap="4")
        self.assertIn("at most 16", out)
        self.assertEqual(self.state()["cap"], 4)

    def test_refuses_existing_climb(self):
        self.start()
        code, _, err = self.start()
        self.assertEqual(code, 1)
        self.assertIn("already holds a climb", err)

    def test_cap_range(self):
        for cap in ("0", "9"):
            code, _, err = self.start(cap=cap)
            self.assertEqual(code, 1)
            self.assertIn("give 1 to 8", err)
            self.assertIn("correct command", err)

    def test_property_count_and_form(self):
        few = self.top / "few.md"
        few.write_text("a: ten\nb: ten\n", encoding="utf-8")
        self.assertIn("give 3 to 7", self.start(properties=few)[2])
        many = self.top / "many.md"
        many.write_text("".join(f"p{n}: ten\n" for n in range(8)), encoding="utf-8")
        self.assertIn("give 3 to 7", self.start(properties=many)[2])
        bad = self.top / "bad.md"
        bad.write_text("a: ten\nB C: ten\nc: ten\n", encoding="utf-8")
        self.assertIn("line 2", self.start(properties=bad)[2])
        twice = self.top / "twice.md"
        twice.write_text("a: ten\na: ten\nc: ten\n", encoding="utf-8")
        self.assertIn("twice", self.start(properties=twice)[2])

    def test_empty_intent(self):
        self.intent.write_text("  \n", encoding="utf-8")
        code, _, err = self.start()
        self.assertEqual(code, 1)
        self.assertIn("--intent", err)


class BriefTest(Base):
    def setUp(self):
        super().setUp()
        self.start()

    def test_three_fixed_briefs_with_everything(self):
        code, out, _ = run(["brief", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertIn("agents: 3 graders", out)
        folder = self.folder()
        self.assertEqual((folder / "shop.py").read_text(encoding="utf-8"), CODE)
        for grader in GRADERS:
            text = (folder / "briefs" / f"{grader}.txt").read_text(encoding="utf-8")
            self.assertIn("Show twenty items per page.", text)
            self.assertIn(str(folder / "shop.py"), text)
            self.assertIn("correctness: every input gives the right result", text)
            self.assertIn("A grade under 8 needs a finding", text)
            self.assertIn("try to prove the finding wrong", text)
            self.assertIn(str(folder / "replies" / f"{grader}.md"), text)
            self.assertIn(f'"lens": "{grader}"', text)

    def test_neutral_folder_has_no_number(self):
        run(["brief", "--dir", str(self.dir)])
        self.assertRegex(self.state()["rounds"][0]["folder"], r"^[a-z]+$")

    def test_brief_reveals_no_round_or_earlier_grade(self):
        self.round(value=6.5, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.revise(CODE + "line 21\n")
        run(["brief", "--dir", str(self.dir)])
        folder = self.folder()
        text = (folder / "briefs" / "breaker.txt").read_text(encoding="utf-8")
        relative = text.replace(str(self.dir), "DIR")
        for word in ("round", "version", "revis", "earlier", "previous", "v1", "v2", "6.5", "the page drops"):
            self.assertNotIn(word, relative.lower())
        self.assertNotRegex(relative, r"\b[rv][0-9]")
        self.assertEqual((folder / "shop.py").read_text(encoding="utf-8"), CODE + "line 21\n")

    def test_same_stances_every_round(self):
        self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.revise(CODE + "x\n")
        run(["brief", "--dir", str(self.dir)])
        names = sorted(p.stem for p in (self.folder() / "briefs").glob("*.txt"))
        self.assertEqual(names, sorted(GRADERS))
        self.assertEqual(len({r["folder"] for r in self.state()["rounds"]}), 2)

    def test_refuses_second_brief_and_graded_version(self):
        run(["brief", "--dir", str(self.dir)])
        code, _, err = run(["brief", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("run check", err)


class CheckTest(Base):
    def setUp(self):
        super().setUp()
        self.start()
        run(["brief", "--dir", str(self.dir)])

    def check(self):
        return run(["check", "--dir", str(self.dir)])

    def test_missing_reply_is_not_run(self):
        self.answer(only=("builder", "user"))
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("breaker: not run (no breaker.md)", out)
        self.assertIn("rerun once with the same brief: breaker", out)
        self.assertEqual(self.state()["rounds"][0]["stage"], "briefed")
        self.assertEqual(run(["score", "--dir", str(self.dir)])[0], 1)

    def bad(self, grades_, text=None):
        self.answer(only=("builder", "user"))
        path = self.folder() / "replies" / "breaker.md"
        path.write_text(text or reply("breaker", grades_, [finding()]), encoding="utf-8")
        code, out, _ = self.check()
        self.assertEqual(code, 1)
        return out

    def test_malformed(self):
        self.assertIn("no json block", self.bad(None, "no json here"))

    def test_missing_grade(self):
        self.assertIn("no grade for 'safety'", self.bad({"correctness": 9, "clarity": 9}))

    def test_out_of_range_grade(self):
        self.assertIn("not a whole or half number", self.bad(grades(11)))
        self.assertIn("not a whole or half number", self.bad(grades(7.3)))
        self.assertIn("not a whole or half number", self.bad(grades(True)))

    def test_quoted_grade_counts_as_its_number(self):
        self.answer()
        (self.folder() / "replies" / "user.md").write_text(reply("user", grades("9.5")), encoding="utf-8")
        code, out, _ = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("not a whole or half number", self.bad(grades("11")))
        self.assertIn("not a whole or half number", self.bad(grades("high")))

    def test_unknown_property(self):
        self.assertIn("unknown property 'speed'", self.bad({**grades(9), "speed": 9}))

    def test_low_grade_needs_finding(self):
        text = reply("breaker", grades(5))
        self.assertIn("under 8 with no finding", self.bad(None, text))

    def test_artifact_name_with_a_space_is_checked(self):
        spaced = self.top / "deploy guide.md"
        spaced.write_text(CODE, encoding="utf-8")
        self.artifact, self.dir = spaced, self.top / "spaced"
        self.start()
        run(["brief", "--dir", str(self.dir)])
        self.answer(5, [finding("deploy guide.md:3")])
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("agents: 1 checker", out)

    def test_one_checker_brief_for_cited_important(self):
        self.answer(findings=[
            finding("shop.py:3"),
            finding("shop.py:99", claim="wrong line"),
            finding("shop.py:5", severity="nit", claim="a nit"),
            finding("climb/copies/x/shop.py:4", claim="far"),
        ])
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("agents: 1 checker", out)
        self.assertIn("BAD-CITATION: the file has 20 lines", out)
        briefs = list(self.folder().glob("checker*.txt"))
        self.assertEqual(len(briefs), 1)
        text = briefs[0].read_text(encoding="utf-8")
        self.assertIn("confirmed|refuted|unclear", text)
        self.assertIn("wrong_result", text)
        self.assertNotIn("a nit", text)
        self.assertNotIn("wrong line", text)

    def test_below_root_citation(self):
        name = self.folder().name
        self.answer(findings=[finding(f"{name}/shop.py:4")])
        _, out, _ = self.check()
        self.assertIn("shop.py:4 [to check]", out)

    def test_no_important_means_zero_agents(self):
        self.answer(findings=[finding(severity="nit")])
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("agents: 0", out)
        self.assertFalse((self.folder() / "checker.txt").exists())


class ScoreTest(Base):
    def setUp(self):
        super().setUp()
        self.start()

    def test_missing_checker_is_not_scored(self):
        run(["brief", "--dir", str(self.dir)])
        self.answer(value=6, findings=[finding()])
        run(["check", "--dir", str(self.dir)])
        code, out, _ = run(["score", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("not scored", out)
        self.assertEqual(self.state()["rounds"][0]["stage"], "checked")
        (self.folder() / "checker.md").write_text("garbage", encoding="utf-8")
        self.assertEqual(run(["score", "--dir", str(self.dir)])[0], 1)
        (self.folder() / "checker.md").write_text(checker([]), encoding="utf-8")
        self.assertEqual(run(["score", "--dir", str(self.dir)])[0], 1)

    def test_median_total_and_open(self):
        run(["brief", "--dir", str(self.dir)])
        values = {"builder": (6, 9, 10), "breaker": (7, 8, 4), "user": (9, 9, 9)}
        for grader, (a, b, c) in values.items():
            text = reply(grader, {"correctness": a, "clarity": b, "safety": c}, [finding(), finding("shop.py:8")])
            (self.folder() / "replies" / f"{grader}.md").write_text(text, encoding="utf-8")
        run(["check", "--dir", str(self.dir)])
        ids = [f["id"] for f in self.state()["rounds"][0]["findings"]]
        items = [(fid, "confirmed") for fid in ids[:2]] + [(fid, "refuted") for fid in ids[2:4]]
        items += [(fid, "unclear") for fid in ids[4:]]
        (self.folder() / "checker.md").write_text(checker(items), encoding="utf-8")
        code, out, _ = run(["score", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        row = self.state()["rounds"][0]
        self.assertEqual(row["medians"], {"correctness": 7, "clarity": 9, "safety": 9})
        self.assertEqual(row["total"], 8.33)
        self.assertEqual(row["open"], 2)
        self.assertIn("total: 8.33", out)
        self.assertIn("open: 2", out)
        self.assertIn("UNCLEAR", out)
        self.assertIn("reason: why", out)
        self.assertIn("fix: use <=", out)
        self.assertIn("best: v1", out)
        self.assertIn("decision: continue from v1", out)

    def test_stop_clean(self):
        out = self.round(value=9)
        self.assertIn("decision: stop: clean", out)
        self.assertIn("cast: best=v1; worse=none; fixed=none", out)

    def test_clean_needs_every_median_at_least_eight(self):
        out = self.round(value=7.5, findings=[finding(severity="nit")])
        self.assertIn("decision: continue from v1", out)

    def test_unclear_is_not_open(self):
        out = self.round(value=9, findings=[finding()], verdicts=[("F1", "unclear")])
        self.assertIn("open: 0", out)
        self.assertIn("decision: stop: unclear", out)

    def test_open_fault_is_never_called_fixed_and_finish_can_repeat(self):
        both = [finding(), finding("shop.py:9", claim="other")]
        self.round(value=7, findings=both, verdicts=[("F1", "confirmed"), ("F2", "confirmed")])
        self.revise(CODE + "better\n")
        out = self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.assertIn("verdict: BETTER", out)
        self.assertIn("fixed=none", out)
        target = self.top / "out.py"
        argv = ["finish", "--dir", str(self.dir), "--out", str(target)]
        self.assertEqual(run(argv)[0], 0)
        self.assertEqual(run(argv)[0], 0)

    def test_worse_round_keeps_best_and_finish_gives_best(self):
        self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.revise(CODE + "better\n", note="fix the loop")
        out = self.round(value=7.5)
        self.assertIn("verdict: BETTER", out)
        self.assertIn("fixed=shop.py:3", out)
        self.revise(CODE + "worse\n", note="rename")
        out = self.round(value=6, findings=[finding(), finding("shop.py:9")],
                         verdicts=[("F1", "confirmed"), ("F2", "confirmed")])
        self.assertIn("verdict: WORSE", out)
        self.assertIn("best: v2", out)
        self.assertIn("decision: continue from v2", out)
        self.assertIn("worse=v3", out)
        self.assertIn(str(self.dir / "versions" / "v2" / "shop.py"), out)
        self.assertEqual(self.state()["best"], 2)
        target = self.top / "out.py"
        code, out, _ = run(["finish", "--dir", str(self.dir), "--out", str(target)])
        self.assertEqual(code, 0)
        self.assertEqual(target.read_text(encoding="utf-8"), CODE + "better\n")
        self.assertRegex(out, r"v3\s+6\s+2\s+WORSE\s+from v2: rename")
        self.assertRegex(out, r"v1\s+7\s+1\s+BASE\s+original")

    def test_stop_flat(self):
        self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.revise(CODE + "a\n")
        out = self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.assertIn("verdict: EQUAL", out)
        self.assertIn("decision: continue from v1", out)
        self.revise(CODE + "b\n")
        out = self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.assertIn("decision: stop: flat", out)

    def test_stop_cap(self):
        self.tearDown()
        self.setUp()
        self.dir = self.top / "capped"
        self.start(cap="2")
        self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.revise(CODE + "a\n")
        out = self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.assertIn("decision: stop: cap", out)

    def test_clean_beats_flat_and_cap(self):
        self.tearDown()
        self.setUp()
        self.dir = self.top / "order"
        self.start(cap="1")
        out = self.round(value=9)
        self.assertIn("decision: stop: clean", out)

    def test_flat_beats_cap(self):
        self.tearDown()
        self.setUp()
        self.dir = self.top / "order"
        self.start(cap="3")
        self.round(value=7, findings=[finding()], verdicts=[("F1", "confirmed")])
        for text in ("a\n", "b\n"):
            self.revise(CODE + text)
            out = self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        self.assertIn("decision: stop: flat", out)

    def test_brief_refused_after_stop(self):
        self.round(value=9)
        code, _, err = run(["brief", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("stop: clean", err)


class ReviseFinishTest(Base):
    def setUp(self):
        super().setUp()
        self.start()

    def test_revise_only_after_continue(self):
        code, _, err = self.revise(CODE + "x\n")
        self.assertEqual(code, 1)
        self.assertIn("only after score said continue", err)

    def test_revise_refuses_identical(self):
        self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        code, _, err = self.revise(CODE)
        self.assertEqual(code, 1)
        self.assertIn("nothing changed", err)

    def test_revise_records_parent_and_refuses_twice(self):
        self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        code, out, _ = self.revise(CODE + "x\n")
        self.assertEqual(code, 0)
        self.assertIn("made from: v1", out)
        self.assertEqual(self.state()["versions"][1]["from"], 1)
        self.assertEqual(self.revise(CODE + "y\n")[0], 1)

    def test_revise_empty_note(self):
        self.round(value=6, findings=[finding()], verdicts=[("F1", "confirmed")])
        code, _, err = self.revise(CODE + "x\n", note="  ")
        self.assertEqual(code, 1)
        self.assertIn("--note is empty", err)

    def test_finish_refuses_overwrite_of_changed_file(self):
        self.round(value=9)
        target = self.top / "other.py"
        target.write_text("mine\n", encoding="utf-8")
        code, _, err = run(["finish", "--dir", str(self.dir), "--out", str(target)])
        self.assertEqual(code, 1)
        self.assertIn("refusing to overwrite", err)
        self.assertEqual(target.read_text(encoding="utf-8"), "mine\n")
        code, _, _ = run(["finish", "--dir", str(self.dir), "--out", str(self.artifact)])
        self.assertEqual(code, 0)

    def test_finish_before_any_score(self):
        code, _, err = run(["finish", "--dir", str(self.dir), "--out", str(self.top / "o.py")])
        self.assertEqual(code, 1)
        self.assertIn("no version is scored", err)

    def test_no_climb(self):
        code, _, err = run(["brief", "--dir", str(self.top / "none")])
        self.assertEqual(code, 1)
        self.assertIn("run start first", err)
        self.assertIn("correct command", err)


MEASURE = """import pathlib
values = pathlib.Path("values.txt").read_text().split()
counter = pathlib.Path("counter.txt")
count = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(count + 1))
print("warming up")
print(values[count % len(values)])
"""

GATE = """import pathlib, sys
sys.exit(0 if pathlib.Path("gate.txt").read_text().strip() == "green" else 1)
"""


class MetricTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name)
        self.work = self.top / "work"
        self.work.mkdir()
        (self.work / "measure.py").write_text(MEASURE, encoding="utf-8")
        (self.work / "gate.py").write_text(GATE, encoding="utf-8")
        self.values("10")
        (self.work / "gate.txt").write_text("green", encoding="utf-8")
        self.dir = self.top / "metric"

    def tearDown(self):
        self.tmp.cleanup()

    def values(self, text):
        (self.work / "values.txt").write_text(text, encoding="utf-8")
        (self.work / "counter.txt").write_text("0", encoding="utf-8")

    def start(self, *extra, attempts="1", cap="3", target="5"):
        python = shlex.quote(sys.executable)
        return run([
            "metric-start", "--dir", str(self.dir), "--runs", "3", "--direction", "lower",
            "--target", target, "--attempts", attempts, "--cap", cap, "--cwd", str(self.work),
            "--measure", f"{python} measure.py", "--gate", f"{python} gate.py", *extra,
        ])

    def attempt(self, text="cache the lookup"):
        return run(["metric-try", "--dir", str(self.dir), "--hypothesis", text])

    def rows(self):
        return (self.dir / "decisions.tsv").read_text(encoding="utf-8").splitlines()

    def test_baseline_and_noise(self):
        self.values("10 12 11")
        code, out, _ = self.start()
        self.assertEqual(code, 0, out)
        self.assertIn("baseline: 11", out)
        self.assertIn("noise: 2", out)
        self.assertIn("agents: 0", out)
        self.assertEqual(len(self.rows()), 2)
        state = json.loads((self.dir / "metric.json").read_text(encoding="utf-8"))
        self.assertEqual(state["values"], [10, 12, 11])

    def test_red_gate_at_start_refused(self):
        (self.work / "gate.txt").write_text("red", encoding="utf-8")
        code, _, err = self.start()
        self.assertEqual(code, 1)
        self.assertIn("gate failed", err)
        self.assertFalse((self.dir / "metric.json").exists())

    def test_runs_range(self):
        code, _, err = run(["metric-start", "--dir", str(self.dir), "--runs", "2", "--direction", "lower",
                            "--target", "1", "--cwd", str(self.work), "--measure", "x", "--gate", "y"])
        self.assertEqual(code, 1)
        self.assertIn("give 3 to 15", err)

    def test_keep_then_target(self):
        self.start(attempts="2")
        self.values("8")
        code, out, _ = self.attempt()
        self.assertEqual(code, 0)
        self.assertIn("attempt 1: KEEP", out)
        self.assertIn("decision: continue", out)
        self.values("4")
        _, out, _ = self.attempt("skip the second parse")
        self.assertIn("KEEP", out)
        self.assertIn("decision: stop: target", out)
        self.assertIn("KEEP", self.rows()[-1])
        code, _, err = self.attempt()
        self.assertEqual(code, 1)
        self.assertIn("stopped", err)

    def test_target_waits_for_minimum_attempts(self):
        self.start(attempts="2")
        self.values("4")
        _, out, _ = self.attempt()
        self.assertIn("decision: continue", out)

    def test_noise_bigger_than_gain_is_revert(self):
        self.start()
        self.values("9 12 8")
        _, out, _ = self.attempt()
        self.assertIn("attempt 1: REVERT (gain 1 is not above the noise 4)", out)
        self.assertIn("undo exactly the files changed in attempt 1", out)
        self.assertIn("best: 10", out)

    def test_baseline_noise_counts_too(self):
        self.values("9 11 10")
        self.start()
        self.values("9")
        _, out, _ = self.attempt()
        self.assertIn("REVERT (gain 1 is not above the noise 2)", out)

    def test_red_gate_is_revert(self):
        self.start()
        self.values("1")
        (self.work / "gate.txt").write_text("red", encoding="utf-8")
        _, out, _ = self.attempt()
        self.assertIn("REVERT (gate failed with exit 1)", out)
        self.assertIn("\tred\t", self.rows()[-1])

    def test_failed_measure_is_revert(self):
        self.start()
        self.values("fast")
        _, out, _ = self.attempt()
        self.assertIn("REVERT (measure run 1 printed no number on its last line)", out)

    def test_changed_frozen_file_refused(self):
        self.start("--frozen", "measure.py,gate.py")
        (self.work / "measure.py").write_text(MEASURE + "\n", encoding="utf-8")
        code, _, err = self.attempt()
        self.assertEqual(code, 1)
        self.assertIn("frozen file", err)
        self.assertIn("not counted", err)
        self.assertEqual(len(self.rows()), 2)

    def test_missing_frozen_file_at_start(self):
        code, _, err = self.start("--frozen", "nope.py")
        self.assertEqual(code, 1)
        self.assertIn("--frozen nope.py is not a file", err)

    def test_stop_cap(self):
        self.start(cap="2", target="0")
        self.attempt()
        _, out, _ = self.attempt()
        self.assertIn("decision: stop: cap", out)

    def test_timeout(self):
        python = shlex.quote(sys.executable)
        (self.work / "slow.py").write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
        code, _, err = run([
            "metric-start", "--dir", str(self.dir), "--direction", "lower", "--target", "1",
            "--cwd", str(self.work), "--measure", f"{python} measure.py", "--gate", f"{python} slow.py",
            "--timeout", "0.2",
        ])
        self.assertEqual(code, 1)
        self.assertIn("timed out after 0.2 s", err)

    def test_no_shell(self):
        python = shlex.quote(sys.executable)
        code, _, _ = run([
            "metric-start", "--dir", str(self.dir), "--direction", "lower", "--target", "1",
            "--cwd", str(self.work), "--measure", f"{python} measure.py", "--gate", f"{python} gate.py > out.txt",
        ])
        self.assertEqual(code, 0)
        self.assertFalse((self.work / "out.txt").exists())


class SkillTest(unittest.TestCase):
    def test_skill_and_properties(self):
        folder = SCRIPT.parent.parent
        skill = (folder / "SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(skill.splitlines()), 120)
        self.assertIn("disable-model-invocation: true", skill)
        self.assertIn('argument-hint: "[clean] [go | max rounds] [metric] what to make better"', skill)
        props = (folder / "properties.md").read_text(encoding="utf-8")
        for kind in ("code", "plan", "document", "skill", "design"):
            self.assertRegex(props, rf"(?m)^## {kind}$")
        self.assertTrue(re.search(r"(?m)^- [a-z-]+: .+$", props))


class BoardTest(Base):
    def test_board_before_any_round(self):
        self.start()
        code, out, _ = run(["board", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertIn("no round yet", out)

    def test_board_shows_graders_and_checker_but_no_grade(self):
        self.start()
        run(["brief", "--dir", str(self.dir)])
        self.answer(9, [finding("shop.py:4")], only=("builder",))
        (self.folder() / "replies" / "breaker.md").write_text("no json", encoding="utf-8")
        code, out, _ = run(["board", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertIn("- builder: back", out)
        self.assertIn("- breaker: back, unreadable", out)
        self.assertIn("- user: out", out)
        self.assertNotIn("9", out.replace("board, round 1", ""))
        self.answer(9, [finding("shop.py:4")])
        run(["check", "--dir", str(self.dir)])
        _, out, _ = run(["board", "--dir", str(self.dir)])
        self.assertIn("- checker: out", out)


if __name__ == "__main__":
    unittest.main()
