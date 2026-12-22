#!/usr/bin/env python3
"""whiplash - a coding agent (Claude Code, Codex) may not stop until your check passes.

One stdlib-only file: the hooks (`hook-stop`, `hook-prompt`, `hook-session-start`) and
the CLI (`init`, `status`, `off`, `loop`).

While a task is armed, each attempt to end the turn runs the `--verify` command. Pass: done.
Fail: the agent gets the output and goes on. `<whiplash>BLOCKED: question</whiplash>` hands a
question to the human, but only when the agent insists: "this looks impossible, may I lower
the target?" is the usual way out and is often wrong.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.4.0"
STATE = Path(".whiplash") / "state.json"
NOTES = Path(".whiplash") / "NOTES.md"
SESSION_ENV_VARS = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")

DEFAULTS = {
    "active": False,
    "status": "idle",       # running | blocked | done | gave_up | idle
    "goal": "",
    "verify": "",           # shell command that must exit 0
    "verify_timeout": 900,  # seconds
    "max_nudges": 30,       # failed attempts before giving up
    "max_minutes": 180,     # wall-clock limit, 0 = none
    "nudges": 0,
    "stall": 0,             # consecutive failed verifications with nothing changed
    "blocked": 0,           # consecutive BLOCKED claims sent back
    "fingerprint": "",
    "session_id": "",       # owning session; "" = first session that knows about the task
    "started_at": 0,
    "reason": "",
}
STALL_GIVEUP = 3
BLOCKED_BOUNCES = 2

# Background commands that never finish: having one running is not "waiting for a result".
SERVER_RE = re.compile(r"\b(dev|serve|server|start|watch|preview|up)\b|tail -f|--reload|runserver|http\.server", re.I)
BLOCKED_RE = re.compile(r"<whiplash>\s*BLOCKED\s*:\s*(.*?)\s*</whiplash>", re.I | re.S)
# Only in a transcript once a session was armed, nudged or started by `loop`.
AWARE_MARKERS = ("whiplash.py", "[whiplash")

# The human turning it off or checking, as the whole message.
OFF_RE = re.compile(
    r"^\s*/?(whiplash|whip)\s+(off|stop|disable)\s*[.!。！]?\s*$|^\s*(停止鞭策|关闭鞭策|关掉whiplash|关闭\s*whiplash|whiplash\s*关闭)\s*[.!。！]?\s*$",
    re.IGNORECASE,
)
STATUS_RE = re.compile(r"^\s*/?(whiplash|whip)\s+status\s*\??\s*$", re.IGNORECASE)

KEEP_GOING = ("The user set this finish line. Fix the cause, not the check: work out why it fails, then try an "
              "approach you have not tried yet. Doubting that it can be reached is not a reason to stop.")
BLOCKED_CHECK = (
    "[whiplash] BLOCKED is only for something you need and cannot get yourself, such as access or credentials. "
    "That the target looks unreachable, or asking for an easier one, does not count: the user already decided "
    "that. If that is your reason, go on with an approach you have not tried. Only if you really lack access, "
    "repeat the question.")
ASK = "<whiplash>BLOCKED: your question</whiplash>"


# ------------------------------------------------------------------------- helpers

def find_root(start) -> Path | None:
    p = Path(start or os.getcwd()).resolve()
    return next((d for d in (p, *p.parents) if (d / STATE).is_file()), None)


def load(root: Path) -> dict:
    data = json.loads((root / STATE).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("state is not a JSON object")
    return {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}


def save(root: Path, st: dict) -> None:
    path = root / STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def agent_session() -> str:
    return next((os.environ[v] for v in SESSION_ENV_VARS if os.environ.get(v)), "")


def git(root, *args) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20,
                           encoding="utf-8", errors="replace")
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def fingerprint(root: Path, output: str) -> str:
    parts = (git(root, "rev-parse", "HEAD"), git(root, "status", "--porcelain", "-uall"),
             git(root, "diff", "HEAD"), output)
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def minutes(st: dict) -> float:
    return (time.time() - st["started_at"]) / 60 if st["started_at"] else 0.0


def describe(st: dict) -> str:
    gate = f"until `{st['verify']}` passes, {st['nudges']} failed attempt(s)"
    tail = f" - {st['reason']}" if st["reason"] else ""
    return f"whiplash: {st['status'] if st['active'] or st['status'] != 'running' else 'off'}, {gate}, {minutes(st):.0f} min{tail}"


def run_verify(root: Path, st: dict) -> tuple[bool, str]:
    try:
        r = subprocess.run(st["verify"], shell=True, cwd=root, capture_output=True, text=True,
                           timeout=st["verify_timeout"], encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return False, f"timed out after {st['verify_timeout']} s"
    return r.returncode == 0, f"exit {r.returncode}\n{(r.stdout + r.stderr)[-3000:]}"


def tail(path, limit=2_000_000) -> str:
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, os.path.getsize(path) - limit))
            return fh.read().decode("utf-8", errors="replace")
    except (OSError, TypeError):
        return ""


def owns(st: dict, hook: dict) -> bool:
    """Is this the session the task belongs to? A task armed from a terminal or by `loop` is
    claimed by the first session whose transcript shows that it knows about it."""
    sid = str(hook.get("session_id") or "")
    if st["session_id"]:
        return not sid or sid == st["session_id"]
    if hook.get("transcript_path"):
        seen = tail(hook["transcript_path"]) + str(hook.get("last_assistant_message") or "")
        if not any(m in seen for m in AWARE_MARKERS):
            return False
    st["session_id"] = sid
    return True


def waiting(hook: dict) -> bool:
    """The turn ended only to wait for background work, whose completion wakes the agent."""
    return any(isinstance(t, dict) and t.get("status", "running") == "running"
               and not SERVER_RE.search(str(t.get("command") or "")) for t in hook.get("background_tasks") or [])


def emit(**obj) -> int:
    print(json.dumps(obj, ensure_ascii=False))
    return 0


def read_hook() -> dict:
    try:
        data = json.loads(sys.stdin.read() or "{}")
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


# ------------------------------------------------------------------------- hooks

def decide(root: Path, st: dict, hook: dict) -> str | None:
    """Text to send the agent back with, or None to let it stop. Updates st."""
    def end(status, reason=""):
        st.update(status=status, reason=reason, active=status == "blocked")

    blocked = BLOCKED_RE.findall(str(hook.get("last_assistant_message") or ""))
    question = blocked[-1] if blocked and len(blocked[-1]) >= 8 else ""
    ok, out = run_verify(root, st)
    if ok:
        return end("done", "verified")
    if question and st["blocked"] >= BLOCKED_BOUNCES:
        return end("blocked", question)
    if st["max_minutes"] and minutes(st) > st["max_minutes"]:
        return end("gave_up", f"time limit of {st['max_minutes']:g} min reached")
    if st["nudges"] >= st["max_nudges"]:
        return end("gave_up", f"check still fails after {st['max_nudges']} attempts")
    fp = fingerprint(root, out)
    st["stall"] = st["stall"] + 1 if fp == st["fingerprint"] and not question else 0
    st["fingerprint"] = fp
    if st["stall"] >= STALL_GIVEUP:
        return end("gave_up", f"nothing changed in {STALL_GIVEUP} attempts and the check still fails")
    st["status"] = "running"
    st["nudges"] += 1
    st["blocked"] = st["blocked"] + 1 if question else 0
    if question:
        return BLOCKED_CHECK
    return f"[whiplash {st['nudges']}] Not finished: `{st['verify']}` fails.\n{out}\n{KEEP_GOING}"


def cmd_hook_stop(_args) -> int:
    hook = read_hook()
    root = find_root(hook.get("cwd"))
    if root is None:
        return 0
    try:
        st = load(root)
        if not st["active"] or not st["verify"] or not owns(st, hook):
            return 0
        if waiting(hook):
            return 0
        push = decide(root, st, hook)
        save(root, st)
    except Exception as exc:  # never trap the agent because of our own bug
        return emit(systemMessage=f"whiplash: letting the agent stop, internal error: {exc!r}")
    if push:
        return emit(decision="block", reason=push)
    return emit(systemMessage=describe(st))


def cmd_hook_prompt(_args) -> int:
    """`whiplash off` / `whiplash status` typed by the human; any other reply resumes the task."""
    hook = read_hook()
    prompt, sid = str(hook.get("prompt") or ""), str(hook.get("session_id") or "")
    root = find_root(hook.get("cwd"))
    try:
        st = load(root) if root else None
    except (OSError, ValueError):
        st = None
    mine = st is not None and (not st["session_id"] or st["session_id"] == sid)

    if OFF_RE.match(prompt) or STATUS_RE.match(prompt):
        if not mine:
            return emit(decision="block", reason="whiplash: no task of this session here.")
        if OFF_RE.match(prompt):
            st.update(active=False, status="idle", reason="")
            save(root, st)
            return emit(decision="block", reason="whiplash: off. The agent can stop normally now.")
        return emit(decision="block", reason=describe(st))

    if prompt.lstrip().startswith("<task-notification>"):
        return 0  # sent by the harness, not typed by the human
    if st and st["active"]:
        if mine:  # the human is back: fresh budget, and resume after BLOCKED
            st.update(status="running", nudges=0, stall=0, blocked=0, reason="", started_at=time.time(), session_id=sid)
            save(root, st)
        return 0

    return 0


def cmd_hook_session_start(_args) -> int:
    """After compaction or resume, remind the owning session of the task."""
    hook = read_hook()
    root = find_root(hook.get("cwd"))
    if root is None or hook.get("source") not in ("compact", "resume"):
        return 0
    try:
        st = load(root)
    except (OSError, ValueError):
        return 0
    if not st["active"] or st["session_id"] != hook.get("session_id"):
        return 0
    gate = f" It is finished when `{st['verify']}` passes."
    notes = f" Read {NOTES} first." if (root / NOTES).exists() else ""
    return emit(hookSpecificOutput={"hookEventName": "SessionStart", "additionalContext":
                f"[whiplash] You are in the middle of this task: {st['goal']}{gate}{notes}"})


# ------------------------------------------------------------------------- CLI

def arm(root: Path, goal, session="", **options) -> dict:
    st = {**DEFAULTS, "goal": goal, "session_id": session, "active": True, "status": "running",
          "started_at": time.time()}
    st.update({k: v for k, v in options.items() if v is not None})
    save(root, st)
    exclude = git(root, "rev-parse", "--git-path", "info/exclude").strip()
    if exclude:
        path = root / exclude
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if ".whiplash/" not in text.split():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text + ("" if not text or text.endswith("\n") else "\n") + ".whiplash/\n", encoding="utf-8")
    return st


def cmd_init(args) -> int:
    root, sid = Path(args.dir or os.getcwd()).resolve(), agent_session()
    # Inside an agent session, update the task it already has instead of starting another.
    if sid and not (root / STATE).exists():
        root = find_root(root) or root
    try:
        old = load(root)
    except (OSError, ValueError):
        old = {**DEFAULTS}
    if old["active"]:
        if sid and old["session_id"] and old["session_id"] != sid:
            print("whiplash: another session's task is active here")
            return 1
        if sid and old["verify"] and args.verify not in (None, old["verify"]):
            print(f"whiplash: an agent may not change the verify command ({old['verify']}). If it is wrong, ask: "
                  f"{ASK}")
            return 1
    if not (args.verify or old["verify"]):
        print("whiplash: give the finish line with --verify \"<command that exits 0 when the task is done>\"")
        return 1
    carry = old if old["active"] else {}
    st = arm(root, args.goal or old["goal"], sid, **{
        k: getattr(args, k) if getattr(args, k) is not None else carry.get(k)
        for k in ("verify", "max_nudges", "max_minutes", "verify_timeout")})
    if not st["verify"]:
        st["verify"] = old["verify"]
        save(root, st)
    if carry and sid:  # re-running init must not refill the budget
        st.update(nudges=old["nudges"], blocked=old["blocked"], started_at=old["started_at"])
        save(root, st)
    print(f"whiplash armed in {root}: ends when `{st['verify']}` passes")
    return 0


def cmd_status(args) -> int:
    root = find_root(args.dir)
    if root is None:
        print("whiplash: nothing armed here")
        return 1
    st = load(root)
    print(json.dumps(st, ensure_ascii=False, indent=2) if args.json else f"{describe(st)}\ngoal: {st['goal']}")
    return 0


def cmd_off(args) -> int:
    root = find_root(args.dir)
    if root is None:
        print("whiplash: nothing armed here")
        return 0
    if agent_session():
        print(f"whiplash: only the user can switch this off. To ask them something, end with {ASK}")
        return 1
    st = load(root)
    st.update(active=False, status="idle", reason="")
    save(root, st)
    print("whiplash: off")
    return 0


def cmd_loop(args) -> int:
    """Fresh headless sessions until the verify command passes. Survives crashes and full contexts."""
    root = find_root(args.dir)
    if root is None or not load(root)["verify"]:
        print('whiplash: loop needs a finish line, run `init "<goal>" --verify "<command>"` first')
        return 1
    extra = args.agent_args[1:] if args.agent_args[:1] == ["--"] else args.agent_args
    for rnd in range(1, args.max_rounds + 1):
        st = load(root)
        if run_verify(root, st)[0]:
            st.update(active=False, status="done", reason="verified")
            save(root, st)
            print("whiplash: DONE")
            return 0
        st.update(active=True, status="running", nudges=0, stall=0, blocked=0, session_id="", reason="", started_at=time.time())
        save(root, st)
        prompt = (f"[whiplash loop] Task: {st['goal']}\nIt is finished when `{st['verify']}` passes. Earlier sessions "
                  f"may have worked on it: read {NOTES} if it exists and check git status. Before you end, write "
                  f"what the next session needs to know (what failed, what is left) into {NOTES}.")
        cmd = {"claude": ["claude", "-p", prompt, *extra], "codex": ["codex", "exec", *extra, prompt]}.get(
            args.agent, [*shlex.split(args.agent), *extra, prompt])
        print(f"=== whiplash round {rnd}/{args.max_rounds}", flush=True)
        try:
            subprocess.call(cmd, cwd=root, stdin=subprocess.DEVNULL)
        except FileNotFoundError:
            print(f"whiplash: command not found: {cmd[0]}")
            return 127
        except KeyboardInterrupt:
            return 130
        st = load(root)
        if st["status"] == "blocked":
            print(f"whiplash: BLOCKED - {st['reason']}")
            return 2
    ok = run_verify(root, load(root))[0]
    print("whiplash: DONE" if ok else "whiplash: verification still fails")
    return 0 if ok else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="whiplash", description=__doc__.split("\n")[0])
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("hook-stop", cmd_hook_stop), ("hook-prompt", cmd_hook_prompt),
                     ("hook-session-start", cmd_hook_session_start)):
        sub.add_parser(name).set_defaults(fn=fn)

    p = sub.add_parser("init", help="arm a task in this directory")
    p.add_argument("goal", nargs="?")
    p.add_argument("--verify", help="command that must exit 0 before the agent may stop")
    p.add_argument("--max-nudges", type=int, help="failed attempts before giving up (default 30)")
    p.add_argument("--max-minutes", type=float, help="time limit (default 180, 0 = none)")
    p.add_argument("--verify-timeout", type=int, help="seconds (default 900)")
    p.add_argument("--dir")
    p.set_defaults(fn=cmd_init)
    p = sub.add_parser("status")
    p.add_argument("--json", action="store_true")
    p.add_argument("--dir")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("off", help="disarm")
    p.add_argument("--dir")
    p.set_defaults(fn=cmd_off)
    p = sub.add_parser("loop", help="restart headless sessions until --verify passes")
    p.add_argument("--agent", default="claude", help="claude | codex | any command prefix")
    p.add_argument("--max-rounds", type=int, default=10)
    p.add_argument("--dir")
    p.add_argument("agent_args", nargs=argparse.REMAINDER, help="after --: extra arguments for the agent")
    p.set_defaults(fn=cmd_loop)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
