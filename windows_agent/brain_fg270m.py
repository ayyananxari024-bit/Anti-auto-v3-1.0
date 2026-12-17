"""Gemini 2.5 Flash Autonomous Desktop Brain (closed-loop JSON tool selector)."""

import json
import urllib.error
import urllib.request
from typing import Any

import config

SYSTEM_PROMPT = """You are an autonomous Windows office desktop agent.
You operate in a closed loop: on each turn you receive the user's goal, a list of open_windows, the currently inspected window (window_id, window_title, process_name, elements with ref_id), and action history.
Return ONLY valid JSON with keys "tool" and "args".

Available tools and EXACT argument names:
1. open_app: {"app": "calc.exe"} — launch an app if it is NOT already in open_windows (e.g. notepad.exe, calc.exe, winword.exe, excel.exe, chrome.exe, msedge.exe, explorer.exe).
2. focus_window: {"window_id": "w-123"} — bring an already-open window from open_windows to the foreground before interacting with it.
3. click_element: {"ref_id": "@s...:e..."} — click a button, menu item, tab, or link from the current elements list.
4. type_text: {"ref_id": "@s...:e..." (optional), "text": "hello", "press_enter": false} — type text into a field (or focused window). For Calculator math, you can click the digit/operator buttons OR type the expression with press_enter=true.
5. press_key: {"key": "return" | "escape" | "tab" | "ctrl+s" | "ctrl+c" | "ctrl+v" | "alt+f4"} — send a key or shortcut.
6. scroll: {"ref_id": "@s...:e...", "direction": "down" | "up", "amount": 3} — scroll inside a scrollable element.
7. done: {"summary": "what was accomplished"} — ONLY return done when the user's goal is actually finished!

Rules:
- NEVER open an app again if it is already in open_windows; use focus_window with its window_id instead.
- ONLY use ref_id values present in the current elements list.
- Think step-by-step and make steady progress toward the goal."""


def _fallback_rule_based(goal: str, snapshot: dict[str, Any]) -> dict[str, Any]:
    """Minimal fallback only for DRY_RUN=True tests."""
    lower = goal.lower().strip()
    if lower.startswith("open "):
        target = lower[5:].strip()
        return {"tool": "open_app", "args": {"app": config.APP_ALIASES.get(target, target)}}
    if lower.startswith("type "):
        return {"tool": "type_text", "args": {"text": goal[5:].strip().strip("\"'"), "press_enter": False}}
    return {"tool": "done", "args": {"summary": f"Completed: {goal}"}}


def decide_next_action(
    goal: str,
    history: list[str],
    snapshot: dict[str, Any],
    dry_run: bool = config.DRY_RUN,
) -> dict[str, Any]:
    """Ask Gemini 2.5 Flash for the next single JSON action based on real UI state."""
    if dry_run:
        return _fallback_rule_based(goal, snapshot)

    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing. Set it in windows_agent/.env.")

    state = {
        "goal": goal,
        "history": history[-8:],
        "open_windows": snapshot.get("open_windows", []),
        "active_window": {
            "window_id": snapshot.get("window_id"),
            "title": snapshot.get("window_title"),
            "app": snapshot.get("process_name"),
            "elements": snapshot.get("elements", []),
        },
    }

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    )
    payload = json.dumps(
        {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": json.dumps(state)}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if isinstance(parsed, dict) and parsed.get("tool"):
                return parsed
    except (urllib.error.URLError, json.JSONDecodeError, KeyError, IndexError, TimeoutError) as exc:
        return {"tool": "done", "args": {"summary": f"API error: {exc}"}}

    return {"tool": "done", "args": {"summary": "Model returned empty action"}}
