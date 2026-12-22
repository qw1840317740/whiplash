"""End-to-end tests: run the real script as a subprocess, the way the agents do."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "whiplash" / "scripts" / "whiplash.py"
STRIP = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")


class WhiplashTest(unittest.TestCase):
    def setUp(self):
        self.new_dir()

    def new_dir(self, git=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        if git:
            subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)

    def run_cli(self, *args, stdin=None, agent=None, cwd=None, **env):
        """agent: session id, as if called from inside that agent session."""
        e = {k: v for k, v in os.environ.items() if k not in STRIP}
        e.update(env)
        if agent:
            e["CLAUDE_CODE_SESSION_ID"] = agent
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.dir, input=stdin, env=e,
                              capture_output=True, text=True, timeout=60)

    def init(self, *extra, agent="s1", goal="build it"):
        if "--verify" not in extra:
            extra = ("--verify", "false", *extra)
        r = self.run_cli("init", goal, *extra, agent=agent)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def hook(self, name, session="s1", env=None, **payload):
        payload = {"session_id": session, "cwd": str(self.dir), "transcript_path": None, **payload}
        r = self.run_cli(name, stdin=json.dumps(payload), **(env or {}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def stop(self, message="All done!", **kw):
        return self.hook("hook-stop", last_assistant_message=message, **kw)

    def prompt(self, text, **kw):
        return self.hook("hook-prompt", prompt=text, **kw)

    def state(self):
        return json.loads((self.dir / ".whiplash" / "state.json").read_text())

    def patch_state(self, **kw):
        (self.dir / ".whiplash" / "state.json").write_text(json.dumps({**self.state(), **kw}))

    # ---- stop
    def test_noop_when_not_armed(self):
        self.assertEqual(self.stop(), {})

    def test_init_needs_a_finish_line(self):
        r = self.run_cli("init", "do it")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--verify", r.stdout)
        self.assertFalse((self.dir / ".whiplash").exists())

    def test_time_limit(self):
        self.init("--max-minutes", "10")
        self.patch_state(started_at=time.time() - 3600)
        self.assertIn("time limit", self.stop()["systemMessage"])

    def test_waiting_for_background_work_is_not_stopping(self):
        self.init()
        job = {"id": "x", "type": "shell", "status": "running", "command": "python3 train.py"}
        self.assertEqual(self.stop("started", background_tasks=[job]), {})
        self.assertEqual((self.state()["nudges"], self.state()["active"]), (0, True))
        server = {**job, "command": "npm run dev"}
        self.assertEqual(self.stop("x", background_tasks=[server])["decision"], "block")
        self.prompt("<task-notification>keep going</task-notification>")
        self.assertEqual(self.state()["nudges"], 1)  # not a human reply

    # ---- stop: verify
    def test_verify_blocks_until_it_passes(self):
        self.init("--verify", "echo boom; test -f ok")
        out = self.stop()
        self.assertEqual(out["decision"], "block")
        self.assertIn("boom", out["reason"])
        (self.dir / "ok").touch()
        self.assertIn("verified", self.stop()["systemMessage"])
        self.assertFalse(self.state()["active"])

    def test_verify_gives_up_when_nothing_changes(self):
        self.init("--verify", "false")
        for _ in range(3):
            self.assertEqual(self.stop()["decision"], "block")
        self.assertIn("nothing changed", self.stop()["systemMessage"])

    def test_verify_max_nudges_and_progress_resets_stall(self):
        self.init("--verify", "false", "--max-nudges", "6")
        for i in range(6):
            (self.dir / f"f{i}").touch()
            self.assertEqual(self.stop()["decision"], "block")
        self.assertIn("after 6 attempts", self.stop()["systemMessage"])

    def test_verify_timeout(self):
        self.init("--verify", "sleep 5", "--verify-timeout", "1")
        self.assertIn("timed out", self.stop()["reason"])

    # ---- blocked
    def test_blocked_is_sent_back_twice_then_pauses_until_human_replies(self):
        self.init()
        ask = "<whiplash>BLOCKED: Stripe or Adyen?</whiplash>"
        for _ in range(2):
            self.assertIn("does not count", self.stop(ask)["reason"])
        self.assertIn("Stripe or Adyen?", self.stop(ask)["systemMessage"])
        self.assertEqual(self.state()["status"], "blocked")
        self.prompt("Stripe")
        self.assertEqual((self.state()["status"], self.state()["nudges"]), ("running", 0))
        self.assertEqual(self.stop(ask)["decision"], "block")

    def test_blocked_needs_a_question_and_is_not_advertised(self):
        self.init()
        reason = self.stop("<whiplash>BLOCKED: </whiplash>")["reason"]
        self.assertIn("fails", reason)
        self.assertNotIn("BLOCKED", reason)

    # ---- sessions
    def test_other_sessions_are_left_alone(self):
        self.init()
        self.assertEqual(self.stop(session="s2"), {})

    def test_unowned_task_claimed_only_by_aware_session(self):
        self.init(agent=None)
        t = self.dir / "t.jsonl"
        t.write_text('{"skills": "whiplash: keeps you working"}\n')
        self.assertEqual(self.stop(transcript_path=str(t)), {})
        t.write_text("[whiplash loop] Task: x\n")
        self.assertEqual(self.stop(transcript_path=str(t))["decision"], "block")
        self.assertEqual(self.state()["session_id"], "s1")

    def test_works_from_subdirectory(self):
        self.init()
        sub = self.dir / "a" / "b"
        sub.mkdir(parents=True)
        self.assertEqual(self.stop(cwd=str(sub))["decision"], "block")

    def test_bad_input_and_corrupt_state_let_the_agent_stop(self):
        self.assertEqual(self.run_cli("hook-stop", stdin="not json").stdout, "")
        self.init()
        (self.dir / ".whiplash" / "state.json").write_text("{broken")
        self.assertIn("internal error", self.stop()["systemMessage"])
        self.assertEqual(self.prompt("hello"), {})

    def test_state_from_older_version_loads(self):
        self.init()
        self.patch_state(mode="explore", min_minutes=20, rounds=3)
        self.assertEqual(self.stop()["decision"], "block")

    # ---- agent may not weaken the gate
    def test_agent_cannot_switch_off_or_swap_verify(self):
        self.init("--verify", "false")
        self.assertEqual(self.run_cli("off", agent="s1").returncode, 1)
        self.assertEqual(self.run_cli("init", "--verify", "true", agent="s1").returncode, 1)
        self.assertEqual(self.state()["verify"], "false")
        self.assertEqual(self.run_cli("off").returncode, 0)  # the human can
        self.assertFalse(self.state()["active"])

    def test_agent_rerunning_init_does_not_refill_budget(self):
        self.init()
        self.stop()
        self.init()
        self.assertEqual(self.state()["nudges"], 1)

    def test_rearm_reuses_finish_line(self):
        self.init("--verify", "test -f ok")
        self.run_cli("off")
        self.assertEqual(self.run_cli("init", "again").returncode, 0)
        self.assertEqual((self.state()["verify"], self.state()["active"]), ("test -f ok", True))

    def test_agent_cannot_take_over_another_sessions_task(self):
        self.init()
        self.assertEqual(self.run_cli("init", "mine", agent="s2").returncode, 1)

    # ---- prompt hook
    def test_prompts_never_arm(self):
        self.assertEqual(self.prompt("keep trying different approaches"), {})
        self.assertFalse((self.dir / ".whiplash").exists())

    def test_off_and_status_messages(self):
        self.init()
        self.assertIn("0 failed", self.prompt("whiplash status")["reason"])
        self.assertIn("no task", self.prompt("whiplash off", session="s2")["reason"])
        self.assertIn("off", self.prompt("停止鞭策")["reason"])
        self.assertEqual(self.stop(), {})

    # ---- the rest
    def test_session_start_reminds_owner_after_compaction(self):
        self.init("--verify", "make test")
        out = self.hook("hook-session-start", source="compact")
        self.assertIn("make test", out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.hook("hook-session-start", source="startup"), {})
        self.assertEqual(self.hook("hook-session-start", source="compact", session="s2"), {})

    def test_git_exclude_added_once(self):
        self.init()
        self.init()
        text = (self.dir / ".git" / "info" / "exclude").read_text()
        self.assertEqual(text.count(".whiplash/"), 1)

    def test_status_cli(self):
        self.assertEqual(self.run_cli("status").returncode, 1)
        self.init()
        self.assertIn("goal: build it", self.run_cli("status").stdout)
        self.assertEqual(json.loads(self.run_cli("status", "--json").stdout)["verify"], "false")

    def test_loop_restarts_until_verified(self):
        self.init("--verify", "test $(cat n 2>/dev/null || echo 0) -ge 2", agent=None)
        fake = self.dir / "agent.py"
        fake.write_text("import pathlib\np = pathlib.Path('n')\n"
                        "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))\n")
        r = self.run_cli("loop", "--agent", f"{sys.executable} {fake}", "--max-rounds", "5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.dir / "n").read_text(), "2")
        self.assertEqual(self.state()["status"], "done")

    def test_loop_needs_a_task(self):
        self.assertEqual(self.run_cli("loop").returncode, 1)


if __name__ == "__main__":
    unittest.main()
