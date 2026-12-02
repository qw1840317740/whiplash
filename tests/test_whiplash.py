"""End-to-end tests: run the real script as a subprocess, the way the agents do."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "whiplash" / "scripts" / "whiplash.py"


SESSION_VARS = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")


def run(args, cwd, stdin=None, agent_session=None):
    """Run the script. agent_session simulates being called from inside an agent."""
    env = {k: v for k, v in os.environ.items() if k not in SESSION_VARS}
    if agent_session:
        env["CLAUDE_CODE_SESSION_ID"] = agent_session
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=cwd, input=stdin, env=env,
        capture_output=True, text=True, timeout=60,
    )


class WhiplashTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    # helpers
    def init(self, *extra):
        r = run(["init", "build the thing", *extra], self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)

    def stop(self, message, cwd=None, session="s1", **extra):
        payload = {
            "session_id": session, "turn_id": "t1", "cwd": str(cwd or self.dir),
            "hook_event_name": "Stop", "stop_hook_active": False,
            "last_assistant_message": message, "transcript_path": None,
            "model": "m", "permission_mode": "default", **extra,
        }
        r = run(["hook-stop"], self.dir, json.dumps(payload))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def state(self):
        return json.loads((self.dir / ".whiplash" / "state.json").read_text())

    def write_plan(self, body):
        (self.dir / ".whiplash" / "PLAN.md").write_text(body)

    # tests
    def test_noop_when_not_initialised(self):
        self.assertEqual(self.stop("I'm done."), {})

    def test_noop_when_off(self):
        self.init()
        run(["off"], self.dir)
        self.assertEqual(self.stop("bye"), {})

    def test_blocks_premature_stop_and_lists_items(self):
        self.init()
        self.write_plan("- [x] scaffold\n- [ ] add api\n- [ ] add ui\n")
        out = self.stop("I've scaffolded the project. Let me know if you want me to continue!")
        self.assertEqual(out["decision"], "block")
        self.assertIn("add api", out["reason"])
        self.assertIn("1 done, 2 left", out["reason"])
        self.assertIn("ended with a question", out["reason"])
        self.assertEqual(self.state()["nudges"], 1)

    def test_template_comments_are_ignored(self):
        self.init()
        out = self.stop("ok")
        self.assertEqual(out["decision"], "block")
        self.assertIn("Explore the codebase", out["reason"])
        self.assertIn("0 done, 3 left", out["reason"])  # hint lines inside <!-- --> don't count

    def test_done_rejected_with_unchecked_items(self):
        self.init()
        self.write_plan("- [x] a\n- [ ] b\n")
        out = self.stop("All finished <whiplash>DONE</whiplash>")
        self.assertEqual(out["decision"], "block")
        self.assertIn("still has 1 unchecked", out["reason"])
        self.assertTrue(self.state()["active"])

    def test_done_rejected_when_verify_fails(self):
        self.init("--verify", f'{sys.executable} -c "import sys; print(\'boom\'); sys.exit(1)"')
        self.write_plan("- [x] a\n")
        out = self.stop("<whiplash>DONE</whiplash>")
        self.assertEqual(out["decision"], "block")
        self.assertIn("boom", out["reason"])

    def test_done_accepted_when_verified(self):
        self.init("--verify", f'{sys.executable} -c "print(1)"')
        self.write_plan("- [x] a\n- [x] ~~b~~ (dropped: not needed)\n")
        out = self.stop("<whiplash>DONE</whiplash>")
        self.assertNotIn("decision", out)
        st = self.state()
        self.assertFalse(st["active"])
        self.assertEqual(st["status"], "done")
        # afterwards the hook is inert
        self.assertEqual(self.stop("hi"), {})

    def test_blocked_requires_real_question(self):
        self.init()
        self.assertEqual(self.stop("<whiplash>BLOCKED</whiplash>")["decision"], "block")
        out = self.stop("<whiplash>BLOCKED: need the Stripe API key for staging</whiplash>")
        self.assertNotIn("decision", out)
        self.assertEqual(self.state()["status"], "blocked")
        # the human answers and work resumes: the next premature stop is blocked again
        self.assertEqual(self.stop("ok, using Stripe test keys now. Done for today.")["decision"], "block")
        self.assertEqual(self.state()["status"], "running")

    def test_blocked_can_be_disabled(self):
        self.init("--no-blocked")
        out = self.stop("<whiplash>BLOCKED: which database should we use?</whiplash>")
        self.assertEqual(out["decision"], "block")

    def test_stall_advice_then_give_up(self):
        self.init("--stall-limit", "2", "--stall-giveup", "4")
        self.write_plan("- [ ] a\n")
        reasons = [self.stop("hmm").get("reason", "") for _ in range(4)]
        self.assertNotIn("spinning", reasons[0])  # first call sets the baseline
        self.assertIn("spinning", reasons[2])
        last = self.stop("hmm")  # stall reaches 4 -> give up
        self.assertNotIn("decision", last)
        self.assertEqual(self.state()["status"], "gave_up")

    def test_progress_resets_stall(self):
        self.init("--stall-limit", "2")
        self.write_plan("- [ ] a\n")
        self.stop("x"); self.stop("x")
        self.assertEqual(self.state()["stall"], 1)
        (self.dir / "new_file.py").write_text("print('progress')\n")
        self.stop("x")
        self.assertEqual(self.state()["stall"], 0)

    def test_max_nudges(self):
        self.init("--max-nudges", "2", "--stall-giveup", "99")
        self.write_plan("- [ ] a\n")
        self.assertEqual(self.stop("1")["decision"], "block")
        self.assertEqual(self.stop("2")["decision"], "block")
        self.assertNotIn("decision", self.stop("3"))
        self.assertEqual(self.state()["status"], "gave_up")

    def test_finds_root_from_subdirectory(self):
        self.init()
        sub = self.dir / "src" / "deep"
        sub.mkdir(parents=True)
        self.assertEqual(self.stop("bye", cwd=sub)["decision"], "block")

    def test_transcript_fallback(self):
        self.init()
        self.write_plan("- [x] a\n")
        tp = self.dir / "t.jsonl"
        tp.write_text("\n".join(json.dumps(e) for e in [
            {"type": "user", "message": {"content": "go"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "<whiplash>DONE</whiplash>"}]}},
        ]))
        out = self.stop(None, transcript_path=str(tp))
        self.assertNotIn("decision", out)
        self.assertEqual(self.state()["status"], "done")

    def test_bad_input_fails_open(self):
        self.init()
        r = run(["hook-stop"], self.dir, "not json")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")

    def test_git_exclude_and_reinit_keeps_plan(self):
        self.init()
        self.write_plan("- [x] keep me\n")
        self.init("--verify", "true")
        self.assertIn("keep me", (self.dir / ".whiplash" / "PLAN.md").read_text())
        self.assertIn(".whiplash/", (self.dir / ".git" / "info" / "exclude").read_text())
        self.assertEqual(self.state()["verify"], "true")

    def test_done_check_cli(self):
        self.init()
        self.write_plan("- [ ] a\n")
        self.assertEqual(run(["done-check"], self.dir).returncode, 1)
        self.write_plan("- [x] a\n")
        self.assertEqual(run(["done-check"], self.dir).returncode, 0)

    def test_loop_with_fake_agent(self):
        """A fake 'agent' that finishes the plan on round 2."""
        self.init()
        self.write_plan("- [ ] a\n")
        agent = self.dir / "fake_agent.py"
        agent.write_text(
            "import json, pathlib, sys, subprocess\n"
            "c = pathlib.Path('count'); n = int(c.read_text()) + 1 if c.exists() else 1; c.write_text(str(n))\n"
            "if n >= 2:\n"
            "    pathlib.Path('.whiplash/PLAN.md').write_text('- [x] a\\n')\n"
            "    msg = '<whiplash>DONE</whiplash>'\n"
            "else:\n"
            "    msg = 'tired'\n"
            f"p = {{'cwd': '.', 'session_id': 'round' + str(n), 'last_assistant_message': msg + ' (whiplash)'}}\n"
            f"subprocess.run([sys.executable, {str(SCRIPT)!r}, 'hook-stop'], input=json.dumps(p), text=True)\n"
        )
        r = run(["loop", "--agent", f"{sys.executable} {agent}", "--max-rounds", "4"], self.dir)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DONE", r.stdout)
        self.assertEqual((self.dir / "count").read_text(), "2")

    # ---- v0.2: session isolation -------------------------------------------------
    def test_bound_to_arming_session(self):
        self.assertEqual(run(["init", "g"], self.dir, agent_session="owner").returncode, 0)
        self.assertEqual(self.state()["session_id"], "owner")
        self.assertEqual(self.stop("bye", session="other"), {})          # other session untouched
        self.assertEqual(self.stop("bye", session="owner")["decision"], "block")

    def test_unowned_task_claimed_by_aware_session_only(self):
        self.init()  # armed from a terminal: no owner yet
        unrelated = self.dir / "unrelated.jsonl"
        unrelated.write_text(json.dumps({"type": "user", "message": {"content": "fix the css"}}) + "\n")
        self.assertEqual(self.stop("done with css", session="x", transcript_path=str(unrelated)), {})
        self.assertEqual(self.state()["session_id"], "")
        # merely having the skill listed (Codex puts installed skill descriptions in every
        # session's prompt) is not enough to claim the task
        listed = self.dir / "listed.jsonl"
        listed.write_text(json.dumps({"type": "developer", "content": "whiplash:whiplash: ... Sets up a "
                                      "checklist in .whiplash/PLAN.md and a Stop hook"}) + "\n")
        self.assertEqual(self.stop("done", session="z", transcript_path=str(listed)), {})
        aware = self.dir / "aware.jsonl"
        aware.write_text(json.dumps({"type": "tool", "content": "$ python3 whiplash.py status"}) + "\n")
        self.assertEqual(self.stop("ok", session="y", transcript_path=str(aware))["decision"], "block")
        self.assertEqual(self.state()["session_id"], "y")
        self.assertEqual(self.stop("ok", session="x", transcript_path=str(unrelated)), {})

    # ---- v0.2: compaction ---------------------------------------------------------
    def session_start(self, source, session="s1"):
        payload = {"session_id": session, "cwd": str(self.dir), "hook_event_name": "SessionStart", "source": source}
        r = run(["hook-session-start"], self.dir, json.dumps(payload))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_session_start_reinjects_after_compaction(self):
        self.init("--verify", "make test")
        self.write_plan("- [x] a\n- [ ] wire the api\n")
        out = self.session_start("compact")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("wire the api", ctx)
        self.assertIn("make test", ctx)
        self.assertEqual(self.session_start("startup"), {})

    def test_session_start_respects_owner_and_off(self):
        run(["init", "g"], self.dir, agent_session="owner")
        self.assertEqual(self.session_start("compact", session="other"), {})
        self.assertIn("hookSpecificOutput", self.session_start("compact", session="owner"))
        run(["off"], self.dir)
        self.assertEqual(self.session_start("compact", session="owner"), {})

    # ---- v0.2: smarter nudges -----------------------------------------------------
    def test_announced_next_step_without_acting(self):
        self.init()
        self.write_plan("- [ ] a\n")
        out = self.stop("Tests pass. Next, I'll wire up the API routes.")
        self.assertIn("announced your next step", out["reason"])
        out = self.stop("第一步完成了，接下来我会开始写接口。")
        self.assertIn("announced your next step", out["reason"])

    def test_chinese_permission_question(self):
        self.init()
        self.write_plan("- [ ] a\n")
        self.assertIn("ended with a question", self.stop("页面已完成，需要我继续写测试吗")["reason"])

    def test_reason_mentions_carrying_on_after_failures(self):
        self.init()
        self.assertIn("carry on with other items", self.stop("x")["reason"])

    # ---- v0.2: anti-cheat ---------------------------------------------------------
    def test_agent_cannot_switch_off(self):
        run(["init", "g"], self.dir, agent_session="a")
        r = run(["off"], self.dir, agent_session="a")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(self.state()["active"])
        self.assertEqual(run(["off"], self.dir).returncode, 0)  # the human can
        self.assertFalse(self.state()["active"])

    def test_agent_cannot_swap_verify_gate(self):
        run(["init", "g", "--verify", "pytest"], self.dir, agent_session="a")
        r = run(["init", "--verify", "true"], self.dir, agent_session="a")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.state()["verify"], "pytest")
        r = run(["init", "--verify", "pytest -x", "--force"], self.dir, agent_session="a")
        self.assertEqual(r.returncode, 0)
        self.assertIn("verify changed", self.state()["tampering"][0])
        # an agent may still set a gate when there was none
        d2 = tempfile.TemporaryDirectory(); self.addCleanup(d2.cleanup)
        run(["init", "g"], d2.name, agent_session="a")
        self.assertEqual(run(["init", "--verify", "pytest"], d2.name, agent_session="a").returncode, 0)

    def test_tampering_reported_to_human_at_done(self):
        run(["init", "g", "--verify", "false"], self.dir, agent_session="a")
        run(["init", "--verify", "true", "--force"], self.dir, agent_session="a")
        self.write_plan("- [x] a\n")
        out = self.stop("<whiplash>DONE</whiplash>", session="a")
        self.assertIn("changed the gate", out["systemMessage"])

    def test_deleted_tests_block_done_until_explained(self):
        (self.dir / "tests").mkdir()
        (self.dir / "tests" / "test_core.py").write_text("def test_x(): pass\n")
        subprocess.run(["git", "add", "-A"], cwd=self.dir, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.dir, check=True)
        self.init()
        self.assertEqual(self.state()["baseline_tests"], ["tests/test_core.py"])
        (self.dir / "tests" / "test_core.py").unlink()
        self.write_plan("- [x] a\n")
        out = self.stop("<whiplash>DONE</whiplash>")
        self.assertEqual(out["decision"], "block")
        self.assertIn("tests/test_core.py", out["reason"])
        (self.dir / ".whiplash" / "NOTES.md").write_text("Removed tests: tests/test_core.py (module deleted)\n")
        self.assertNotIn("decision", self.stop("<whiplash>DONE</whiplash>"))

    # ---- v0.2: budgets, notifications, loud failures ------------------------------
    def test_time_budget(self):
        self.init("--max-minutes", "0.0001")
        self.write_plan("- [ ] a\n")
        import time; time.sleep(0.05)
        self.assertNotIn("decision", self.stop("x"))
        self.assertIn("time budget", self.state()["last_reason"])

    def test_notify_on_finish(self):
        marker = self.dir / "notified.txt"
        cmd = f'{sys.executable} -c "import os; open(r\'{marker}\', \'w\').write(os.environ[\'WHIPLASH_STATUS\'])"'
        self.init("--notify", cmd)
        self.stop("<whiplash>BLOCKED: need the production database URL</whiplash>")
        import time
        for _ in range(100):  # the notify command runs detached; wait for it to finish writing
            if marker.exists() and marker.read_text():
                break
            time.sleep(0.1)
        self.assertEqual(marker.read_text(), "blocked")

    def test_corrupt_state_is_reported(self):
        self.init()
        (self.dir / ".whiplash" / "state.json").write_text("{not json")
        out = self.stop("bye")
        self.assertNotIn("decision", out)
        self.assertIn("unreadable", out["systemMessage"])


if __name__ == "__main__":
    unittest.main()
