#!/usr/bin/env python3
"""llm.py: run one prompt through the `claude` command on the user's own subscription. No API key, ever.

    from llm import ask, LLMError
    data = ask(prompt, system="...", want_json=True)

How it runs: `claude -p --output-format json --tools "" --no-session-persistence --strict-mcp-config`, with the prompt
on stdin and the working folder set to a scratch temp folder, so the call does not load this repo's CLAUDE.md or
hooks and its transcript never lands in the chat folder that dump_chats.py reads.

Test hooks:
  NORTHSTAR_FAKE_LLM=<dir>   no model call at all. Every *.json file in <dir> holds a list of
                             {"match": "<text>", "answer": <anything>}. The first entry whose match text appears
                             in the prompt wins; an entry with match "*" is the fallback. No usage is spent, but each
                             answer still counts against the --max-calls budget, so the cap can be tested.
  dry_run=True               prints the prompt size and returns None.

CLI (to prove the path works):
  python3 packs/footprint/tools/llm.py check                 is the CLI there and signed in? (one tiny call)
  python3 packs/footprint/tools/llm.py ask "<prompt>" [--json] [--dry-run]
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time


class LLMError(RuntimeError):
    pass


MISSING = ("The `claude` command was not found. Install Claude Code (https://claude.com/claude-code), sign in once "
           "by running `claude` in a terminal, then try again.")
SIGNED_OUT = ("The `claude` command is installed but not signed in. Run `claude` once in a terminal, sign in with "
              "your Claude account, then try again.")
_SIGNIN_HINTS = ("not logged in", "please run /login", "invalid api key", "authentication", "login required",
                 "oauth", "unauthorized")


def _fake(prompt):
    d = pathlib.Path(os.environ["NORTHSTAR_FAKE_LLM"])
    entries = []
    for p in sorted(d.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        entries += data if isinstance(data, list) else [data]
    fallback = None
    for e in entries:
        m = e.get("match", "")
        if m == "*":
            fallback = e
        elif m and m in prompt:
            return e.get("answer")
    if fallback is not None:
        return fallback.get("answer")
    raise LLMError(f"fake LLM: no canned answer in {d} matches this prompt")


def extract_json(text):
    """The first JSON object or list in a model reply (fenced or bare)."""
    if text is None:
        raise LLMError("empty reply")
    if not isinstance(text, str):
        return text
    m = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    cand = m.group(1) if m else text
    try:
        return json.loads(cand)
    except ValueError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start = cand.find(opener)
        end = cand.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(cand[start:end + 1])
            except ValueError:
                continue
    raise LLMError("the reply had no JSON in it: " + text[:160].replace("\n", " "))


def calls_counted():
    """True when a call costs real usage (False under the fake hook)."""
    return not os.environ.get("NORTHSTAR_FAKE_LLM")


def ask(prompt, system=None, want_json=True, timeout=300, retries=2, model=None, dry_run=False):
    if dry_run:
        print(f"(dry run) would send {len(prompt):,} characters to claude -p" + (f" with model {model}" if model else ""))
        return None
    if os.environ.get("NORTHSTAR_FAKE_LLM"):
        ans = _fake(prompt)
        return extract_json(ans) if want_json and isinstance(ans, str) else ans
    exe = shutil.which("claude")
    if not exe:
        raise LLMError(MISSING)
    args = [exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence", "--strict-mcp-config"]
    if system:
        args += ["--system-prompt", system]
    if model:
        args += ["--model", model]
    last = None
    for attempt in range(retries + 1):
        with tempfile.TemporaryDirectory(prefix="northstar-llm-") as cwd:
            try:
                r = subprocess.run(args, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd)
            except subprocess.TimeoutExpired:
                last = LLMError(f"claude -p took longer than {timeout} seconds")
                continue
        blob = (r.stdout or "") + "\n" + (r.stderr or "")
        if any(h in blob.lower() for h in _SIGNIN_HINTS) and r.returncode != 0:
            raise LLMError(SIGNED_OUT)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            last = LLMError(f"claude -p gave no JSON envelope (exit {r.returncode}): {blob.strip()[:200]}")
            time.sleep(2 * (attempt + 1))
            continue
        if out.get("is_error"):
            msg = str(out.get("result") or out.get("error") or "unknown error")
            if any(h in msg.lower() for h in _SIGNIN_HINTS):
                raise LLMError(SIGNED_OUT)
            last = LLMError("claude -p said: " + msg[:200])
            time.sleep(2 * (attempt + 1))
            continue
        result = out.get("result", "")
        if not want_json:
            return result
        try:
            return extract_json(result)
        except LLMError as e:
            last = e
            prompt = prompt + "\n\nReturn JSON only, nothing else."
    raise last or LLMError("claude -p failed")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "check":
        try:
            r = ask('Reply with exactly this JSON and nothing else: {"ok": true}', want_json=True, timeout=120, retries=0)
        except LLMError as e:
            print("NOT READY:", e)
            return 1
        print("ready: claude -p answered", json.dumps(r))
        return 0
    if argv[0] == "ask" and len(argv) >= 2:
        try:
            r = ask(argv[1], want_json="--json" in argv, dry_run="--dry-run" in argv)
        except LLMError as e:
            print("error:", e)
            return 1
        if r is not None:
            print(json.dumps(r, indent=1) if not isinstance(r, str) else r)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
