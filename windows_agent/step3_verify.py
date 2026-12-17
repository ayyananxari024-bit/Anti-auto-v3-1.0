"""Step 3 Verification: Deterministic JSON-to-Action Executor."""

from executor import execute_action
from safety import KillSwitch
from ui_inspector import get_ui_snapshot


def main() -> None:
    ks = KillSwitch()
    snapshot = get_ui_snapshot(dry_run=True)

    sequence = [
        {"tool": "open_app", "args": {"app": "notepad.exe"}},
        {"tool": "type_text", "args": {"element_id": 1, "text": "Hello from Step 3", "press_enter": False}},
        {"tool": "click_element", "args": {"element_id": 2, "reason": "Click Save"}},
        {"tool": "click_element", "args": {"element_id": 999}},  # Invalid ID test
        {"tool": "open_app", "args": {"app": "cmd.exe"}},       # Disallowed app test
        {"tool": "done", "args": {"summary": "Sequence complete"}},
    ]

    for action in sequence:
        ok, msg = execute_action(action, snapshot, ks, dry_run=True)
        print(f"ok={ok:<5} | {msg}")


if __name__ == "__main__":
    main()
