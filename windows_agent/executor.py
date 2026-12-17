"""Deterministic JSON-to-Action Executor powered by agent-desktop.exe."""

import subprocess
from typing import Any

import config
from safety import KillSwitch
from ui_inspector import find_agent_desktop

SUPPORTED_TOOLS = {
    "open_app",
    "focus_window",
    "click_element",
    "type_text",
    "press_key",
    "scroll",
    "done",
}


def _find_element(snapshot: dict[str, Any], ref_id: str) -> dict[str, Any] | None:
    for elem in snapshot.get("elements", []):
        if elem.get("ref_id") == ref_id:
            return elem
    return None


def _run_cli(args: list[str], timeout: float = config.ACTION_TIMEOUT_SEC) -> tuple[bool, str]:
    cli = find_agent_desktop()
    if not cli:
        return False, "Error: agent-desktop.exe not found."
    proc = subprocess.run(
        [cli, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode == 0:
        return True, proc.stdout.strip()
    return False, (proc.stderr or proc.stdout).strip()


def execute_action(
    action: dict[str, Any],
    snapshot: dict[str, Any],
    kill_switch: KillSwitch,
    dry_run: bool = config.DRY_RUN,
) -> tuple[bool, str]:
    """Validate and execute a single JSON tool call. Returns (ok, status_message)."""
    if kill_switch.triggered:
        return False, "Aborted: kill-switch triggered."

    tool = action.get("tool")
    args = action.get("args") or {}

    if tool not in SUPPORTED_TOOLS:
        return False, f"Rejected: unsupported tool {tool!r}."

    if tool == "done":
        summary = str(args.get("summary", "Task completed"))
        return True, f"DONE: {summary}"

    if tool == "open_app":
        raw_app = str(args.get("app") or args.get("app_name") or "").strip().lower()
        app = config.APP_ALIASES.get(raw_app, raw_app)
        if not app:
            return False, "Rejected: missing app name."
        if app in config.BLOCKED_ADMIN_APPS:
            return False, f"Rejected: {app!r} is a blocked administrative/registry tool."
        if dry_run:
            return True, f"[DRY-RUN] open_app({app})"
        proc = subprocess.Popen(app, shell=True)
        kill_switch.track_pid(proc.pid)
        return True, f"Launched {app} (PID {proc.pid})"

    if tool == "focus_window":
        window_id = str(args.get("window_id") or "").strip()
        title = str(args.get("title_contains") or args.get("title") or "").strip()
        app = str(args.get("app") or "").strip()
        if not (window_id or title or app):
            return False, "Rejected: provide window_id, title_contains, or app."
        if dry_run:
            return True, f"[DRY-RUN] focus_window({window_id or title or app})"
        cmd = ["--headed", "focus-window"]
        if window_id:
            cmd.extend(["--window-id", window_id])
        elif title:
            cmd.extend(["--title", title])
        else:
            cmd.extend(["--app", app])
        ok, out = _run_cli(cmd)
        return (True, f"Focused window {window_id or title or app}") if ok else (False, f"Focus failed: {out[:160]}")

    if tool == "click_element":
        ref_id = str(args.get("ref_id") or "").strip()
        elem = _find_element(snapshot, ref_id)
        if not ref_id or elem is None:
            return False, f"Rejected: ref_id {ref_id!r} not in current snapshot."
        if dry_run:
            return True, f"[DRY-RUN] click_element({ref_id} {elem.get('name', '')!r})"
        ok, out = _run_cli(["click", ref_id])
        if not ok:
            ok, out = _run_cli(["--headed", "click", ref_id])
        return (True, f"Clicked {elem.get('name', ref_id)!r} ({ref_id})") if ok else (False, f"Click failed: {out[:160]}")

    if tool == "type_text":
        ref_id = str(args.get("ref_id") or "").strip()
        text = str(args.get("text", ""))
        press_enter = bool(args.get("press_enter", False))
        if dry_run:
            return True, f"[DRY-RUN] type_text(ref_id={ref_id!r}, text={text!r}, enter={press_enter})"

        if ref_id and _find_element(snapshot, ref_id) is not None:
            ok, _ = _run_cli(["type", ref_id, text], timeout=10.0)
            if ok:
                if press_enter:
                    _run_cli(["press", "return"])
                return True, f"Typed {text!r} into {ref_id}"

        # Focus target window first, then type via keyboard controller
        wid = snapshot.get("window_id")
        if wid:
            _run_cli(["--headed", "focus-window", "--window-id", str(wid)])
        from pynput.keyboard import Controller, Key
        kb = Controller()
        kb.type(text)
        if press_enter:
            kb.press(Key.enter)
            kb.release(Key.enter)
        return True, f"Typed {text!r}"

    if tool == "press_key":
        key = str(args.get("key", "")).strip().lower()
        if not key:
            return False, "Rejected: missing key."
        if dry_run:
            return True, f"[DRY-RUN] press_key({key!r})"
        wid = snapshot.get("window_id")
        if wid:
            _run_cli(["--headed", "focus-window", "--window-id", str(wid)])
        ok, _ = _run_cli(["--headed", "press", key])
        if ok:
            return True, f"Pressed key {key!r}"
        from pynput.keyboard import Controller, Key
        kb = Controller()
        special = {
            "enter": Key.enter,
            "return": Key.enter,
            "tab": Key.tab,
            "escape": Key.esc,
            "esc": Key.esc,
            "space": Key.space,
            "backspace": Key.backspace,
        }
        k = special.get(key, key)
        kb.press(k)
        kb.release(k)
        return True, f"Pressed key {key!r}"

    if tool == "scroll":
        ref_id = str(args.get("ref_id") or "").strip()
        direction = str(args.get("direction", "down")).strip().lower()
        amount = int(args.get("amount", 3))
        if not ref_id or _find_element(snapshot, ref_id) is None:
            return False, f"Rejected: ref_id {ref_id!r} not in current snapshot."
        if dry_run:
            return True, f"[DRY-RUN] scroll({ref_id}, {direction}, {amount})"
        ok, out = _run_cli(["scroll", ref_id, "--direction", direction, "--amount", str(amount)])
        return (True, f"Scrolled {direction} on {ref_id}") if ok else (False, f"Scroll failed: {out[:160]}")

    return False, "Unhandled tool."
