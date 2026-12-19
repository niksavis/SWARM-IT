import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "zerg" / "scripts" / "zerg.py"
SPEC = importlib.util.spec_from_file_location("zerg", SCRIPT)
zerg = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(zerg)

STUDIOS = "correctness,security,tests"
QUESTION = "Review src/shop.py.\nIntent: show 20 items per page.\nQuestion: what is wrong with it?\n"
CODE = "".join(f"line {n}\n" for n in range(1, 21))


def reply(seat, findings=(), verdict="fail"):
    data = {"lens": seat, "verdict": verdict, "findings": list(findings)}
    return f"My review.\n\n```json\n{json.dumps(data)}\n```\n"


def finding(evidence, severity="important"):
    return {"severity": severity, "claim": "the page drops the last item", "evidence": evidence, "fix": "use <="}


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = zerg.main(argv)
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
        self.dir = self.top / "zerg"
        self.question = self.top / "question.txt"
        self.question.write_text(QUESTION, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def brief(self, seats="12", studios=STUDIOS):
        return run([
            "brief", "--question", str(self.question), "--studios", studios, "--seats", seats,
            "--root", str(self.root), "--dir", str(self.dir),
        ])

    def answer_all(self, skip=()):
        state = json.loads((self.dir / "zerg.json").read_text(encoding="utf-8"))
        for entry in state["seats"]:
            if entry["seat"] in skip:
                continue
            body = reply(entry["seat"], [finding("src/shop.py:4")] if entry["number"] == 1 else [])
            (self.dir / "replies" / f"{entry['seat']}.md").write_text(body, encoding="utf-8")
        return state


class VoiceTest(Base):
    def test_count_line_names_seats_studios_and_waves(self):
        code, out, _ = run(["voice", "--seats", "30", "--studios", "6"])
        self.assertEqual(code, 0)
        self.assertIn("**Agents: 30 reviewers in 6 studios, started in 3 waves of at most 10", out)
        self.assertIn("Go? yes or no**", out)

    def test_go_replaces_the_question(self):
        _, out, _ = run(["voice", "--seats", "10", "--studios", "3", "--go"])
        self.assertIn("You said go.**", out)

    def test_fewer_than_ten_seats_is_refused_with_the_command(self):
        code, _, err = run(["voice", "--seats", "6", "--studios", "3"])
        self.assertEqual(code, 1)
        self.assertIn("--seats must be 10 to 60", err)
        self.assertIn("zerg.py voice", err)


class BriefTest(Base):
    def test_seats_spread_over_studios_with_their_own_reply_file(self):
        code, out, _ = self.brief(seats="11")
        self.assertEqual(code, 0)
        state = json.loads((self.dir / "zerg.json").read_text(encoding="utf-8"))
        per = [sum(e["studio"] == s for e in state["seats"]) for s in STUDIOS.split(",")]
        self.assertEqual(per, [4, 4, 3])
        text = (self.dir / "briefs" / "security-2.txt").read_text(encoding="utf-8")
        self.assertIn("Your lens: security-2", text)
        self.assertIn("seat: 2 of 4 in the security studio", text)
        self.assertIn("Your ground: part 2 of 4.", text)
        self.assertIn("- Read every line of your ground before you answer.", text)
        self.assertNotIn("Read every line of the artifact", text)
        self.assertIn(str(self.dir.resolve() / "replies" / "security-2.md"), text)
        self.assertIn("wave 2:", out)

    def test_unknown_studio_is_refused(self):
        code, _, err = self.brief(studios="correctness,security,vibes")
        self.assertEqual(code, 1)
        self.assertIn("unknown lens 'vibes'", err)

    def test_second_brief_in_the_same_folder_is_refused(self):
        self.brief()
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("use a new --dir", err)


class BoardTest(Base):
    def test_board_counts_back_out_fired_and_never_shows_content(self):
        self.brief(seats="10")
        state = self.answer_all(skip=("tests-1", "tests-2"))
        (self.dir / "replies" / "security-3.md").write_text("no json here", encoding="utf-8")
        run(["fire", "--dir", str(self.dir), "--seat", "tests-2"])
        code, out, _ = run(["board", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertEqual(len(state["seats"]), 10)
        self.assertIn("totals: 7 back, 2 out, 1 fired, 1 back but unreadable", out)
        self.assertIn("2:fired; 3:back; 2r:out", out)
        self.assertNotIn("drops the last item", out)

    def test_fire_refuses_a_seat_that_does_not_exist(self):
        self.brief()
        code, _, err = run(["fire", "--dir", str(self.dir), "--seat", "security-99"])
        self.assertEqual(code, 1)
        self.assertIn("not a seat of this zerg", err)


class CheckTest(Base):
    def test_check_groups_every_seat_on_one_place_and_leaves_fired_out(self):
        self.brief(seats="12")
        self.answer_all()
        run(["fire", "--dir", str(self.dir), "--seat", "tests-4"])
        (self.dir / "replies" / "tests-4-r.md").write_text(reply("tests-4-r"), encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("agents: 1 verifiers, at most 0 reruns", out)
        self.assertNotIn("- tests-4:", out)
        self.assertIn("- tests-4-r: ran", out)
        self.assertTrue((self.dir / "fired" / "tests-4.md").is_file())

    def test_missing_seat_is_named_for_a_rerun(self):
        self.brief(seats="10")
        self.answer_all(skip=("correctness-2",))
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("rerun once with the same brief: correctness-2", out)

    def test_report_names_fired_seats(self):
        self.brief(seats="10")
        state = self.answer_all()
        run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        (self.dir / "replies" / "tests-1-r.md").write_text(reply("tests-1-r"), encoding="utf-8")
        run(["check", "--dir", str(self.dir)])
        ids = json.loads((self.dir / "findings.json").read_text(encoding="utf-8"))["groups"]["G1"]
        data = {"group": "G1", "verdicts": [
            {"id": fid, "verdict": "confirmed", "evidence": "src/shop.py:4", "why": "off by one"} for fid in ids
        ]}
        (self.dir / "verdicts" / "G1.md").write_text(f"```json\n{json.dumps(data)}\n```\n", encoding="utf-8")
        code, out, _ = run(["report", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("guilty=src/shop.py:4", out)
        self.assertIn("fired: tests-1", out)
        self.assertEqual(len(state["seats"]), 10)


class ReviewFixTest(Base):
    def test_fire_after_check_blocks_the_report_until_check_runs_again(self):
        self.brief(seats="10")
        self.answer_all()
        run(["check", "--dir", str(self.dir)])
        code, out, _ = run(["fire", "--dir", str(self.dir), "--seat", "correctness-1"])
        self.assertEqual(code, 0)
        self.assertIn("then run check", out)
        code, _, err = run(["report", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("correctness-1 was fired after the check", err)

    def test_fire_after_the_verifiers_answered_is_refused(self):
        self.brief(seats="10")
        self.answer_all()
        run(["check", "--dir", str(self.dir)])
        (self.dir / "verdicts" / "G1.md").write_text("done", encoding="utf-8")
        code, _, err = run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        self.assertEqual(code, 1)
        self.assertIn("fire a seat before the verifiers start", err)

    def test_board_hides_what_a_broken_reply_says(self):
        self.brief(seats="10")
        body = '```json\n{"lens": "security-1", "verdict": "fail: token check missing"}\n```\n'
        (self.dir / "replies" / "security-1.md").write_text(body, encoding="utf-8")
        (self.dir / "replies" / "security-2.md").write_bytes(b"\xff\xfe broken")
        code, out, _ = run(["board", "--dir", str(self.dir)])
        self.assertEqual(code, 0)
        self.assertNotIn("token check", out)
        self.assertIn("2 back but unreadable", out)

    def test_brief_refuses_a_folder_that_holds_replies(self):
        (self.dir / "replies").mkdir(parents=True)
        (self.dir / "replies" / "correctness.md").write_text("old", encoding="utf-8")
        code, _, err = self.brief()
        self.assertEqual(code, 1)
        self.assertIn("use a new --dir", err)

    def test_more_than_eight_verifiers_gives_no_start_cue(self):
        (self.root / "src" / "shop.py").write_text("".join(f"line {n}\n" for n in range(1, 61)), encoding="utf-8")
        self.brief(seats="10")
        state = json.loads((self.dir / "zerg.json").read_text(encoding="utf-8"))
        for index, entry in enumerate(state["seats"]):
            body = reply(entry["seat"], [finding(f"src/shop.py:{1 + 5 * index}")])
            (self.dir / "replies" / f"{entry['seat']}.md").write_text(body, encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("agents: 10 verifiers", out)
        self.assertNotIn("start the verifiers in the background", out)
        self.assertIn("10 verifiers is more than 8. Start none yet.", out)

    def test_each_wave_mixes_the_studios(self):
        _, out, _ = self.brief(seats="30")
        wave = next(line for line in out.splitlines() if line.startswith("wave 1:"))
        for studio in STUDIOS.split(","):
            self.assertIn(f"{studio}-1", wave)


class RespawnTest(Base):
    def test_fired_seat_respawns_once_on_the_same_ground(self):
        self.brief(seats="10")
        code, out, _ = run(["fire", "--dir", str(self.dir), "--seat", "correctness-2"])
        self.assertEqual(code, 0)
        self.assertIn("respawn: correctness-2-r takes the same ground", out)
        text = (self.dir / "briefs" / "correctness-2-r.txt").read_text(encoding="utf-8")
        self.assertIn("Your lens: correctness-2-r", text)
        self.assertIn("Your ground: part 2 of 4.", text)
        code, out, _ = run(["fire", "--dir", str(self.dir), "--seat", "correctness-2-r"])
        self.assertEqual(code, 0)
        self.assertIn("no respawn: correctness-2-r was already the respawn of correctness-2", out)
        self.assertFalse((self.dir / "briefs" / "correctness-2-r-r.txt").exists())

    def test_firing_twice_is_refused(self):
        self.brief(seats="10")
        run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        code, _, err = run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        self.assertEqual(code, 1)
        self.assertIn("tests-1 is already fired", err)

    def test_check_waits_for_the_respawn_and_reads_it(self):
        self.brief(seats="10")
        self.answer_all()
        run(["fire", "--dir", str(self.dir), "--seat", "tests-2"])
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("rerun once with the same brief: tests-2-r", out)
        (self.dir / "replies" / "tests-2-r.md").write_text(reply("tests-2-r"), encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("- tests-2-r: ran", out)
        _, board, _ = run(["board", "--dir", str(self.dir)])
        self.assertIn("2:fired", board)
        self.assertIn("2r:back", board)


class SecondReviewTest(Base):
    def test_old_state_without_question_fires_without_respawn_and_without_crash(self):
        self.brief(seats="10")
        path = self.dir / "zerg.json"
        state = json.loads(path.read_text(encoding="utf-8"))
        del state["question"]
        path.write_text(json.dumps(state), encoding="utf-8")
        code, out, _ = run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        self.assertEqual(code, 0)
        self.assertIn("no respawn: this zerg.json was written before respawns existed", out)

    def test_respawn_message_says_wait_and_counts_the_agent(self):
        self.brief(seats="10")
        _, out, _ = run(["fire", "--dir", str(self.dir), "--seat", "tests-1"])
        self.assertIn("It is one more agent", out)
        self.assertIn("wait until the respawn is back, then run check", out)
        self.assertNotIn("replaces", out)

    def test_count_line_names_respawns(self):
        _, out, _ = run(["voice", "--seats", "10", "--studios", "3"])
        self.assertIn("plus 1 respawn per seat you fire", out)

    def test_check_survives_a_reply_that_is_not_utf8_and_asks_for_a_rerun(self):
        self.brief(seats="10")
        self.answer_all()
        (self.dir / "replies" / "tests-2.md").write_bytes(b"\xff\xfe broken")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("unreadable: tests-2", out)
        self.assertIn("rerun once with the same brief: tests-2", out)


class HelperTest(Base):
    def test_no_helper_before_half_the_seats_are_back(self):
        self.brief(seats="10")
        self.answer_all(skip=tuple(f"correctness-{n}" for n in range(1, 5)) + ("security-1", "security-2"))
        code, _, err = run(["help", "--dir", str(self.dir), "--seat", "correctness-1"])
        self.assertEqual(code, 1)
        self.assertIn("is not slow", err)

    def test_board_names_slow_seats_and_helper_covers_the_ground(self):
        self.brief(seats="10")
        self.answer_all(skip=("tests-2",))
        _, board, _ = run(["board", "--dir", str(self.dir)])
        self.assertIn("slow: tests-2;", board)
        code, out, _ = run(["help", "--dir", str(self.dir), "--seat", "tests-2"])
        self.assertEqual(code, 0)
        self.assertIn("helper: tests-2-h takes the ground of tests-2", out)
        text = (self.dir / "briefs" / "tests-2-h.txt").read_text(encoding="utf-8")
        self.assertIn("Your ground: part 2 of 3.", text)
        (self.dir / "replies" / "tests-2-h.md").write_text(reply("tests-2-h"), encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("covered: tests-2 by its helper tests-2-h", out)
        self.assertNotIn("rerun once", out)

    def test_original_back_first_drops_the_helper(self):
        self.brief(seats="10")
        self.answer_all(skip=("tests-2",))
        run(["help", "--dir", str(self.dir), "--seat", "tests-2"])
        (self.dir / "replies" / "tests-2.md").write_text(reply("tests-2"), encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("covered: helper tests-2-h is not needed", out)

    def test_neither_back_reruns_only_the_original(self):
        self.brief(seats="10")
        self.answer_all(skip=("tests-2",))
        run(["help", "--dir", str(self.dir), "--seat", "tests-2"])
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertIn("rerun once with the same brief: tests-2\n", out)

    def test_one_helper_per_seat(self):
        self.brief(seats="10")
        self.answer_all(skip=("tests-2",))
        run(["help", "--dir", str(self.dir), "--seat", "tests-2"])
        code, _, err = run(["help", "--dir", str(self.dir), "--seat", "tests-2"])
        self.assertEqual(code, 1)
        self.assertIn("is not slow", err)

    def test_count_line_names_helpers(self):
        _, out, _ = run(["voice", "--seats", "10", "--studios", "3"])
        self.assertIn("1 helper per slow seat you pick", out)


class ThirdReviewTest(Base):
    def test_fired_helper_never_covers_the_original(self):
        self.brief(seats="10")
        self.answer_all(skip=("correctness-1", "tests-3"))
        run(["help", "--dir", str(self.dir), "--seat", "correctness-1"])
        (self.dir / "replies" / "correctness-1-h.md").write_text(reply("correctness-1-h"), encoding="utf-8")
        run(["fire", "--dir", str(self.dir), "--seat", "correctness-1-h"])
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 1)
        self.assertNotIn("covered: correctness-1 by", out)
        self.assertIn("rerun once with the same brief: correctness-1, tests-3", out)

    def test_respawned_helper_that_is_back_covers_the_original(self):
        self.brief(seats="10")
        self.answer_all(skip=("correctness-1",))
        run(["help", "--dir", str(self.dir), "--seat", "correctness-1"])
        run(["fire", "--dir", str(self.dir), "--seat", "correctness-1-h"])
        (self.dir / "replies" / "correctness-1-h-r.md").write_text(reply("correctness-1-h-r"), encoding="utf-8")
        code, out, _ = run(["check", "--dir", str(self.dir)])
        self.assertEqual(code, 0, out)
        self.assertIn("covered: correctness-1 by its helper correctness-1-h-r", out)

    def test_board_prints_no_slow_line_after_check(self):
        self.brief(seats="10")
        self.answer_all(skip=("tests-3",))
        run(["check", "--dir", str(self.dir)])
        _, board, _ = run(["board", "--dir", str(self.dir)])
        self.assertNotIn("slow:", board)


if __name__ == "__main__":
    unittest.main()
