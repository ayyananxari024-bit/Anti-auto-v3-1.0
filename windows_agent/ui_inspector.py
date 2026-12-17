"""Accessibility Tree Reader & Pruner using agent-desktop JSON."""

import json
import shutil
import subprocess
from typing import Any

import config

SELF_WINDOW_TITLE = "Windows Desktop Agent"

INTERACTIVE_ROLES = {
    "button",
    "textfield",
    "edit",
    "document",
    "menuitem",
    "checkbox",
    "radiobutton",
    "combobox",
    "listitem",
    "tab",
    "tabitem",
    "link",
    "hyperlink",
    "text",
    "textarea",
    "spinbutton",
    "slider",
    "switch",
}


def find_agent_desktop() -> str | None:
    """Return path to agent-desktop CLI in local bin/ or on PATH."""
    local_bin = config.BASE_DIR / "bin" / "agent-desktop.exe"
    if local_bin.exists():
        return str(local_bin)
    return shutil.which("agent-desktop")


def list_open_windows(dry_run: bool = config.DRY_RUN) -> list[dict[str, Any]]:
    """Return visible open windows (excluding the agent's own GUI window)."""
    if dry_run:
        return [
            {"id": "w-1", "title": "Untitled - Notepad", "app": "notepad.exe", "focused": True}
        ]

    cli = find_agent_desktop()
    if not cli:
        return []

    proc = subprocess.run(
        [cli, "list-windows"],
        capture_output=True,
        text=True,
        timeout=config.ACTION_TIMEOUT_SEC,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return []

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []

    windows: list[dict[str, Any]] = []
    for w in payload.get("data") or []:
        title = str(w.get("title") or "").strip()
        if not w.get("visible", True) or not title or title == SELF_WINDOW_TITLE:
            continue
        windows.append(
            {
                "id": w.get("id"),
                "title": title[:80],
                "app": w.get("app_name", ""),
                "focused": bool(w.get("is_focused", False)),
                "minimized": bool(w.get("minimized", False)),
            }
        )
    return windows


def prune_elements(
    tree_root: dict[str, Any] | list[dict[str, Any]],
    max_elements: int = 60,
) -> list[dict[str, Any]]:
    """Flatten/filter agent-desktop data.tree nodes to compact actionable controls with @ref_id."""
    pruned: list[dict[str, Any]] = []
    if isinstance(tree_root, dict):
        stack: list[dict[str, Any]] = [tree_root]
    else:
        stack = list(reversed(tree_root))

    while stack and len(pruned) < max_elements:
        node = stack.pop()
        children = node.get("children") or []
        if children:
            stack.extend(reversed(children))

        ref_id = str(node.get("ref_id") or "").strip()
        if not ref_id:
            continue

        states = set(node.get("states") or [])
        if "disabled" in states or "offscreen" in states:
            continue

        role = str(node.get("role") or "").strip().lower()
        name = str(node.get("name") or "").strip()
        value = str(node.get("value") or "").strip()
        actions = [str(a) for a in (node.get("available_actions") or [])]

        if role not in INTERACTIVE_ROLES and "Click" not in actions and "SetValue" not in actions:
            continue
        if not name and not value and role not in ("textfield", "edit", "document", "textarea"):
            continue

        item: dict[str, Any] = {
            "ref_id": ref_id,
            "role": role or "control",
            "name": name[:80],
        }
        if value:
            item["value"] = value[:80]
        if actions:
            item["actions"] = actions[:4]
        pruned.append(item)

    return pruned


def get_ui_snapshot(
    dry_run: bool = config.DRY_RUN,
    window_id: str | None = None,
) -> dict[str, Any]:
    """Fetch open windows and prune the target window's accessibility tree."""
    if dry_run:
        sample_tree = {
            "role": "window",
            "children": [
                {"ref_id": "@dry:e1", "role": "edit", "name": "Text Editor", "available_actions": ["SetValue"]},
                {"ref_id": "@dry:e2", "role": "button", "name": "Save", "available_actions": ["Click"]},
                {"ref_id": "@dry:e3", "role": "menuitem", "name": "File", "available_actions": ["Click"]},
            ],
        }
        return {
            "window_id": "w-1",
            "window_title": "Untitled - Notepad (DRY-RUN)",
            "process_name": "notepad.exe",
            "open_windows": list_open_windows(dry_run=True),
            "elements": prune_elements(sample_tree),
        }

    cli = find_agent_desktop()
    if not cli:
        raise FileNotFoundError("agent-desktop.exe not found in bin/ or on PATH.")

    open_windows = list_open_windows(dry_run=False)
    target_wid = window_id
    if not target_wid and open_windows:
        focused = next((w for w in open_windows if w.get("focused") and not w.get("minimized")), None)
        non_min = next((w for w in open_windows if not w.get("minimized")), None)
        chosen = focused or non_min or open_windows[0]
        target_wid = chosen.get("id")

    cmd = [cli, "snapshot", "-i", "--compact", "--max-depth", "7"]
    if target_wid:
        cmd.extend(["--window-id", str(target_wid)])

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=config.ACTION_TIMEOUT_SEC * 2,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {
            "window_id": target_wid,
            "window_title": "Unknown",
            "process_name": "unknown.exe",
            "open_windows": open_windows,
            "elements": [],
        }

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {
            "window_id": target_wid,
            "window_title": "Unknown",
            "process_name": "unknown.exe",
            "open_windows": open_windows,
            "elements": [],
        }

    data = payload.get("data") or {}
    win = data.get("window") or {}
    tree = data.get("tree") or {}
    return {
        "window_id": win.get("id") or target_wid,
        "window_title": win.get("title") or "Unknown",
        "process_name": data.get("app") or "unknown.exe",
        "open_windows": open_windows,
        "elements": prune_elements(tree),
    }
