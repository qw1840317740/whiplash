#!/usr/bin/env python3
"""whiplash - keep coding agents (Claude Code, Codex) working until the job is done.

One self-contained, stdlib-only file. It is both:

  * the Stop hook   (`whiplash.py hook-stop`, reads the hook JSON on stdin), and
  * the task CLI    (`whiplash.py init|status|on|off|done-check|loop`).

The hook is opt-in per project: it does nothing unless `.whiplash/state.json`
exists (in the hook's cwd or a parent directory) with `"active": true`.

Agent contract (see skills/whiplash/SKILL.md):
  * `.whiplash/PLAN.md` holds the checklist; `- [ ]` items are unfinished work.
  * The agent may only end its turn by printing one of
        <whiplash>DONE</whiplash>
        <whiplash>BLOCKED: <the concrete question for the human></whiplash>
  * Any other attempt to stop is blocked and the agent is told what to do next.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

STATE_DIR = ".whiplash"
STATE_FILE = "state.json"
PLAN_FILE = "PLAN.md"
NOTES_FILE = "NOTES.md"
LOG_FILE = "log.jsonl"

DEFAULTS = {
    "active": False,
    "status": "idle",          # idle | running | blocked | done | gave_up
    "goal": "",
    "verify": "",              # shell command that must exit 0 before DONE is accepted
    "verify_timeout": 900,     # seconds
    "max_nudges": 60,          # hard cap on blocked stops per task
    "stall_limit": 3,          # nudges with no file/plan change before "change approach"
    "stall_giveup": 12,        # nudges with no change before letting the agent stop
    "allow_blocked": True,     # honour <whiplash>BLOCKED: ...</whiplash>
    "nudges": 0,
    "stall": 0,
    "last_fingerprint": "",
    "last_reason": "",
    "created_at": "",
    "updated_at": "",
}

MARKER_RE = re.compile(
    r"<whiplash>\s*(DONE|BLOCKED)\s*(?::\s*(.*?))?\s*</whiplash>",
    re.IGNORECASE | re.DOTALL,
)
UNCHECKED_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[ \]\s+(.*\S)\s*$")
CHECKED_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[[xX]\]\s+")

PLAN_TEMPLATE = """# Goal

{goal}

## Definition of done

<!-- Concrete, checkable conditions. Prefer things a command can verify. -->
- [ ] Every item below is checked
- [ ] Verification passes{verify_line}

## Plan

<!-- Break the goal into small steps (each ~15-60 min of agent work).
     Check items off ( - [x] ) as you finish them. Add items when you discover work.
     Never delete an unfinished item to make the list look done; mark it
     `- [x] ~~item~~ (dropped: why)` instead. -->
- [ ] Explore the codebase / requirements and refine this plan
"""

NOTES_TEMPLATE = """# Working notes

<!-- Facts learned, decisions made, dead ends tried, current hypothesis.
     Keep it short; this is what a fresh session reads to resume. -->
"""


# --------------------------------------------------------------------------- utils

def now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def find_root(start: str | os.PathLike | None) -> Path | None:
    """Nearest directory (start or a parent) containing .whiplash/state.json."""
    try:
        p = Path(start or os.getcwd()).resolve()
    except OSError:
        return None
    for d in (p, *p.parents):
        if (d / STATE_DIR / STATE_FILE).is_file():
            return d
    return None


def load_state(root: Path) -> dict:
    path = root / STATE_DIR / STATE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    merged = dict(DEFAULTS)
    merged.update(data)
    return merged


def save_state(root: Path, state: dict) -> None:
    state["updated_at"] = now()
    path = root / STATE_DIR / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def log_event(root: Path, **event) -> None:
    event.setdefault("ts", now())
    try:
        with open(root / STATE_DIR / LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass


def read_plan(root: Path) -> tuple[str | None, list[str], int]:
    """(plan text or None, unchecked items, checked count)."""
    path = root / STATE_DIR / PLAN_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None, [], 0
    # Ignore anything inside HTML comments (template hints).
    visible = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    unchecked, checked = [], 0
    for line in visible.splitlines():
        m = UNCHECKED_RE.match(line)
        if m:
            unchecked.append(m.group(1))
        elif CHECKED_RE.match(line):
            checked += 1
    return text, unchecked, checked


def _run(cmd: list[str], cwd: Path, timeout: int = 10) -> str:
    try:
        out = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
        return out.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def fingerprint(root: Path) -> str:
    """Cheap signature of 'did anything change since last time'."""
    h = hashlib.sha256()
    plan, _, _ = read_plan(root)
    h.update((plan or "").encode())
    try:
        h.update((root / STATE_DIR / NOTES_FILE).read_bytes())
    except OSError:
        pass
    h.update(_run(["git", "rev-parse", "HEAD"], root).encode())
    h.update(_run(["git", "status", "--porcelain", "--untracked-files=all"], root).encode())
    h.update(_run(["git", "diff", "HEAD"], root, timeout=20).encode())
    return h.hexdigest()


def last_assistant_text(hook: dict) -> str:
    msg = hook.get("last_assistant_message")
    if isinstance(msg, str) and msg:
        return msg
    # Fallback for older Claude Code builds: read the transcript (JSONL).
    tp = hook.get("transcript_path")
    if not tp:
        return ""
    try:
        lines = Path(tp).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines[-400:]):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") != "assistant":
            continue
        content = (entry.get("message") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            texts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
            if texts:
                return "\n".join(texts)
    return ""


def run_verify(root: Path, state: dict) -> tuple[bool, str]:
    cmd = (state.get("verify") or "").strip()
    if not cmd:
        return True, ""
    try:
        res = subprocess.run(
            cmd, shell=True, cwd=root, capture_output=True, text=True,
            timeout=int(state.get("verify_timeout") or 900),
            encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        return False, f"verification command timed out: {cmd}"
    output = (res.stdout or "") + (res.stderr or "")
    tail = output[-3000:]
    return res.returncode == 0, f"$ {cmd}\n(exit {res.returncode})\n{tail}"


# --------------------------------------------------------------------------- hook

PROTOCOL = (
    "How to finish: when every PLAN item is checked and verification passes, end your message "
    "with <whiplash>DONE</whiplash>. Only if you truly need a human decision or something you "
    "cannot obtain (credentials, product choice, access), end with "
    "<whiplash>BLOCKED: the exact question</whiplash>. Do not ask 'shall I continue?', do not "
    "stop to summarise, do not wait for approval of routine steps - keep working."
)

STALL_ADVICE = (
    "Nothing in the repo, PLAN.md or NOTES.md changed for {n} consecutive stop attempts - you are "
    "spinning. Change approach now: split the current item into smaller steps in PLAN.md, write a "
    "minimal reproduction or failing test, read the actual source/logs/docs instead of guessing, "
    "add debug output, or try a different design. Write the new hypothesis into "
    ".whiplash/NOTES.md, then act on it."
)


def decide(root: Path, state: dict, hook: dict) -> tuple[str, str | None, dict]:
    """Return (action, reason, state). action in {'allow', 'block'}."""
    text = last_assistant_text(hook)
    markers = MARKER_RE.findall(text)
    kind, detail = (markers[-1][0].upper(), markers[-1][1].strip()) if markers else (None, "")
    plan, unchecked, checked = read_plan(root)
    goal = state.get("goal") or "(see .whiplash/PLAN.md)"

    if kind == "BLOCKED" and state.get("allow_blocked", True):
        if len(detail) < 8:
            return "block", (
                "[whiplash] BLOCKED needs the concrete question or missing resource, e.g. "
                "<whiplash>BLOCKED: which payment provider should we use, Stripe or Adyen?</whiplash>. "
                "If you can make a reasonable decision yourself, record it in NOTES.md and keep working."
            ), state
        state["status"] = "blocked"
        state["last_reason"] = detail
        return "allow", None, state

    if kind == "DONE":
        if plan is None:
            return "block", (
                "[whiplash] You said DONE but .whiplash/PLAN.md does not exist. Write the plan with the "
                "definition of done, verify each item, check them off, then finish.\n" + PROTOCOL
            ), state
        if unchecked:
            items = "\n".join(f"  - [ ] {u}" for u in unchecked[:8])
            return "block", (
                f"[whiplash] You said DONE but PLAN.md still has {len(unchecked)} unchecked item(s):\n"
                f"{items}\nFinish them (or, if one is truly unnecessary, mark it "
                "`- [x] ~~item~~ (dropped: reason)`), then finish again."
            ), state
        ok, out = run_verify(root, state)
        if not ok:
            return "block", (
                "[whiplash] You said DONE but the verification command failed. Fix it and try again.\n"
                f"{out}"
            ), state
        state["active"] = False
        state["status"] = "done"
        return "allow", None, state

    # No (valid) marker: the agent is trying to stop early.
    state["status"] = "running"  # e.g. the human answered a BLOCKED question and work resumed
    state["nudges"] = int(state.get("nudges", 0)) + 1
    fp = fingerprint(root)
    state["stall"] = int(state.get("stall", 0)) + 1 if fp == state.get("last_fingerprint") else 0
    state["last_fingerprint"] = fp

    if state["nudges"] > int(state.get("max_nudges", 60)):
        state["status"] = "gave_up"
        state["last_reason"] = f"max_nudges ({state.get('max_nudges')}) reached"
        return "allow", None, state
    if state["stall"] >= int(state.get("stall_giveup", 12)):
        state["status"] = "gave_up"
        state["last_reason"] = f"no progress for {state['stall']} stop attempts"
        return "allow", None, state

    parts = [f"[whiplash {state['nudges']}/{state.get('max_nudges')}] The task is not finished - do not stop. Goal: {goal}"]
    if plan is None:
        parts.append(
            "First create .whiplash/PLAN.md: a definition of done and a checklist of small `- [ ]` "
            "steps. Then start on the first step immediately."
        )
    elif unchecked:
        items = "\n".join(f"  - [ ] {u}" for u in unchecked[:5])
        more = f"\n  ... and {len(unchecked) - 5} more" if len(unchecked) > 5 else ""
        parts.append(
            f"Progress: {checked} done, {len(unchecked)} left. Next unchecked items:\n{items}{more}\n"
            "Continue with the first one now. Check items off in PLAN.md as you complete them."
        )
    else:
        parts.append(
            "All PLAN items are checked. Run the verification yourself, then end with "
            "<whiplash>DONE</whiplash>. If you found more work, add it to PLAN.md and continue."
        )
    if text and re.search(r"\?\s*$|should i|shall i|would you like|do you want|let me know|要不要|是否继续|需要我", text[-400:], re.IGNORECASE):
        parts.append(
            "You ended with a question. If it is a routine choice, pick the most reasonable option, "
            "note it in NOTES.md and proceed. Use BLOCKED only for decisions only the human can make."
        )
    if state["stall"] >= int(state.get("stall_limit", 3)):
        parts.append(STALL_ADVICE.format(n=state["stall"]))
    parts.append(PROTOCOL)
    return "block", "\n\n".join(parts), state


def cmd_hook_stop(_args) -> int:
    raw = sys.stdin.read()
    try:
        hook = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return 0  # never break the host agent on bad input
    root = find_root(hook.get("cwd") or os.getcwd())
    if root is None:
        return 0
    state = load_state(root)
    if not state.get("active"):
        return 0
    try:
        action, reason, state = decide(root, state, hook)
    except Exception as exc:  # fail open: a bug here must not trap the agent
        log_event(root, event="error", error=repr(exc))
        return 0
    save_state(root, state)
    log_event(root, event="stop", action=action, status=state.get("status"),
              nudges=state.get("nudges"), stall=state.get("stall"),
              session_id=hook.get("session_id"))
    if action == "block":
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
        return 0
    if state.get("status") == "gave_up":
        print(json.dumps({"systemMessage": f"whiplash: letting the agent stop ({state.get('last_reason')}). "
                          "Inspect .whiplash/ and run `whiplash.py on` to resume."}, ensure_ascii=False))
    elif state.get("status") == "blocked":
        print(json.dumps({"systemMessage": f"whiplash: agent is blocked - {state.get('last_reason')}"},
                         ensure_ascii=False))
    elif state.get("status") == "done":
        print(json.dumps({"systemMessage": "whiplash: task done and verified."}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- CLI

def _root_or_cwd(path: str | None) -> Path:
    if path:
        return Path(path).resolve()
    return find_root(os.getcwd()) or Path.cwd().resolve()


def cmd_init(args) -> int:
    root = Path(args.dir).resolve() if args.dir else Path.cwd().resolve()
    d = root / STATE_DIR
    d.mkdir(parents=True, exist_ok=True)
    existing = load_state(root) if (d / STATE_FILE).exists() else dict(DEFAULTS)
    state = dict(existing)
    state.update({
        "active": True,
        "status": "running",
        "goal": args.goal if args.goal is not None else existing.get("goal", ""),
        "nudges": 0,
        "stall": 0,
        "last_fingerprint": "",
        "last_reason": "",
        "created_at": existing.get("created_at") or now(),
    })
    if args.verify is not None:
        state["verify"] = args.verify
    for key in ("max_nudges", "stall_limit", "stall_giveup", "verify_timeout"):
        val = getattr(args, key)
        if val is not None:
            state[key] = val
    if args.no_blocked:
        state["allow_blocked"] = False
    save_state(root, state)
    plan = d / PLAN_FILE
    if not plan.exists():
        vline = f"  (`{state['verify']}`)" if state.get("verify") else ""
        plan.write_text(PLAN_TEMPLATE.format(goal=state["goal"] or "TODO", verify_line=vline), encoding="utf-8")
    notes = d / NOTES_FILE
    if not notes.exists():
        notes.write_text(NOTES_TEMPLATE, encoding="utf-8")
    _ensure_git_exclude(root)
    log_event(root, event="init", goal=state["goal"], verify=state.get("verify"))
    print(f"whiplash armed in {root}")
    print(f"  goal:    {state['goal'] or '(none - edit .whiplash/PLAN.md)'}")
    print(f"  verify:  {state.get('verify') or '(none)'}")
    print(f"  limits:  max_nudges={state['max_nudges']} stall_limit={state['stall_limit']} stall_giveup={state['stall_giveup']}")
    print(f"  plan:    {plan}")
    return 0


def _ensure_git_exclude(root: Path) -> None:
    """Keep .whiplash/ out of commits without touching tracked files."""
    git_dir = _run(["git", "rev-parse", "--git-dir"], root).strip()
    if not git_dir:
        return
    exclude = (root / git_dir / "info" / "exclude") if not os.path.isabs(git_dir) else Path(git_dir) / "info" / "exclude"
    try:
        current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
        if not any(l.strip() in (".whiplash", ".whiplash/", "/.whiplash/") for l in current.splitlines()):
            exclude.parent.mkdir(parents=True, exist_ok=True)
            with open(exclude, "a", encoding="utf-8") as fh:
                fh.write(("" if current.endswith("\n") or not current else "\n") + ".whiplash/\n")
    except OSError:
        pass


def cmd_status(args) -> int:
    root = find_root(args.dir or os.getcwd())
    if root is None:
        print("whiplash: not initialised here (run `whiplash.py init \"<goal>\"`)")
        return 1
    st = load_state(root)
    _, unchecked, checked = read_plan(root)
    if args.json:
        print(json.dumps({**st, "root": str(root), "unchecked": unchecked, "checked": checked}, ensure_ascii=False, indent=2))
        return 0
    print(f"root:     {root}")
    print(f"active:   {st['active']}   status: {st['status']}")
    print(f"goal:     {st['goal']}")
    print(f"verify:   {st['verify'] or '(none)'}")
    print(f"nudges:   {st['nudges']}/{st['max_nudges']}   stall: {st['stall']} (advice at {st['stall_limit']}, give up at {st['stall_giveup']})")
    print(f"plan:     {checked} checked, {len(unchecked)} open")
    for u in unchecked[:10]:
        print(f"          - [ ] {u}")
    if st.get("last_reason"):
        print(f"note:     {st['last_reason']}")
    return 0


def cmd_on(args) -> int:
    root = find_root(args.dir or os.getcwd())
    if root is None:
        print("whiplash: not initialised here")
        return 1
    st = load_state(root)
    st.update({"active": True, "status": "running", "nudges": 0, "stall": 0, "last_reason": ""})
    save_state(root, st)
    log_event(root, event="on")
    print("whiplash: on")
    return 0


def cmd_off(args) -> int:
    root = find_root(args.dir or os.getcwd())
    if root is None:
        print("whiplash: not initialised here")
        return 0
    st = load_state(root)
    st.update({"active": False, "status": "idle" if st.get("status") == "running" else st.get("status")})
    save_state(root, st)
    log_event(root, event="off")
    print("whiplash: off (the Stop hook is now a no-op here)")
    return 0


def cmd_done_check(args) -> int:
    """What the hook would say if the agent claimed DONE right now."""
    root = find_root(args.dir or os.getcwd())
    if root is None:
        print("whiplash: not initialised here")
        return 1
    st = load_state(root)
    plan, unchecked, _ = read_plan(root)
    if plan is None:
        print("NOT DONE: .whiplash/PLAN.md missing")
        return 1
    if unchecked:
        print(f"NOT DONE: {len(unchecked)} unchecked item(s):")
        for u in unchecked:
            print(f"  - [ ] {u}")
        return 1
    ok, out = run_verify(root, st)
    if not ok:
        print("NOT DONE: verification failed\n" + out)
        return 1
    print("READY: all items checked" + (" and verification passed" if st.get("verify") else ""))
    return 0


LOOP_PROMPT = (
    "You are resuming a long-running task managed by whiplash. Read .whiplash/PLAN.md and "
    ".whiplash/NOTES.md first (they are the source of truth; your memory of earlier sessions is gone). "
    "Then keep working through the unchecked items without stopping, updating PLAN.md and NOTES.md "
    "as you go. Goal: {goal}\n\n" + PROTOCOL
)


def cmd_loop(args) -> int:
    """Outer loop: restart a fresh headless session until DONE / BLOCKED / limits.

    The Stop hook keeps a single session going; this loop survives context
    exhaustion, crashes and sessions that end for other reasons.
    """
    root = _root_or_cwd(args.dir)
    if find_root(root) is None:
        print("whiplash: run `whiplash.py init \"<goal>\"` first")
        return 1
    extra = args.agent_args or []
    if extra and extra[0] == "--":
        extra = extra[1:]
    for rnd in range(1, args.max_rounds + 1):
        st = load_state(root)
        if st.get("status") in ("done", "blocked"):
            print(f"whiplash: status is {st.get('status')}; run `whiplash.py on` to resume")
            return 0 if st.get("status") == "done" else 2
        if not st.get("active"):
            st.update({"active": True, "status": "running"})
        # fresh nudge budget per round, keep the stall counter honest
        st["nudges"] = 0
        save_state(root, st)
        prompt = LOOP_PROMPT.format(goal=st.get("goal") or "(see PLAN.md)")
        if args.agent == "claude":
            cmd = ["claude", "-p", prompt, *extra]
        elif args.agent == "codex":
            cmd = ["codex", "exec", *extra, prompt]
        else:
            cmd = [*shlex.split(args.agent), *extra, prompt]
        print(f"\n=== whiplash loop round {rnd}/{args.max_rounds}: {' '.join(shlex.quote(c) for c in cmd[:3])} ...", flush=True)
        log_event(root, event="loop_round", round=rnd, agent=args.agent)
        try:
            rc = subprocess.call(cmd, cwd=root)
        except FileNotFoundError:
            print(f"whiplash: agent command not found: {cmd[0]}")
            return 127
        except KeyboardInterrupt:
            print("\nwhiplash: interrupted")
            return 130
        st = load_state(root)
        print(f"=== round {rnd} exited rc={rc}, status={st.get('status')}", flush=True)
        if st.get("status") == "done":
            print("whiplash: DONE")
            return 0
        if st.get("status") == "blocked":
            print(f"whiplash: BLOCKED - {st.get('last_reason')}")
            return 2
    print("whiplash: loop finished without DONE")
    return 3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="whiplash", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("hook-stop", help="Stop hook entry point (reads hook JSON on stdin)")

    p = sub.add_parser("init", help="arm whiplash for a task in this directory")
    p.add_argument("goal", nargs="?", default=None)
    p.add_argument("--verify", help="shell command that must pass before DONE is accepted")
    p.add_argument("--max-nudges", dest="max_nudges", type=int)
    p.add_argument("--stall-limit", dest="stall_limit", type=int)
    p.add_argument("--stall-giveup", dest="stall_giveup", type=int)
    p.add_argument("--verify-timeout", dest="verify_timeout", type=int)
    p.add_argument("--no-blocked", action="store_true", help="never accept BLOCKED")
    p.add_argument("--dir")

    p = sub.add_parser("status"); p.add_argument("--dir"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("on"); p.add_argument("--dir")
    p = sub.add_parser("off"); p.add_argument("--dir")
    p = sub.add_parser("done-check", help="would DONE be accepted right now?"); p.add_argument("--dir")

    p = sub.add_parser("loop", help="restart headless sessions until done")
    p.add_argument("--agent", default="claude", help="claude | codex | any command prefix")
    p.add_argument("--max-rounds", type=int, default=10)
    p.add_argument("--dir")
    p.add_argument("agent_args", nargs=argparse.REMAINDER, help="extra args passed to the agent after --")

    args = ap.parse_args(argv)
    return {
        "hook-stop": cmd_hook_stop, "init": cmd_init, "status": cmd_status, "on": cmd_on,
        "off": cmd_off, "done-check": cmd_done_check, "loop": cmd_loop,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
