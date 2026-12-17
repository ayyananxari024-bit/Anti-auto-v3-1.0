"""Main closed-loop runner for the Autonomous Windows Desktop Agent."""

import json
import sys
import time

import config
from brain_fg270m import decide_next_action
from executor import execute_action
from safety import KillSwitch, confirm_action, requires_confirmation
from ui_inspector import get_ui_snapshot, list_open_windows


def run_instruction(
    goal: str,
    dry_run: bool = config.DRY_RUN,
    session_state: dict | None = None,
) -> None:
    ks = KillSwitch()
    ks.start()
    history: list[str] = list(session_state.get("history", [])) if session_state else []
    target_wid: str | None = session_state.get("window_id") if session_state else None
    last_failed_action: str | None = None
    steps_taken = 0

    try:
        while steps_taken < config.MAX_STEPS:
            if ks.triggered:
                break

            snapshot = get_ui_snapshot(dry_run=dry_run, window_id=target_wid)
            action = decide_next_action(goal, history, snapshot, dry_run=dry_run)
            tool = action.get("tool")
            action_sig = json.dumps(action, sort_keys=True)

            if requires_confirmation(f"{tool} {action_sig}"):
                if not confirm_action(f"Risky action for {goal!r}: {action}"):
                    print("[SAFETY] Action cancelled by user.")
                    break

            before_ids = {w.get("id") for w in snapshot.get("open_windows", [])}
            ok, msg = execute_action(action, snapshot, ks, dry_run=dry_run)
            steps_taken += 1
            print(f"[{steps_taken}/{config.MAX_STEPS}] {msg}")
            history.append(f"{tool}({action.get('args')}) -> {msg}")

            if tool == "done":
                break

            if not ok:
                if action_sig == last_failed_action:
                    print("[GUARD] Repeated identical failed action. Halting.")
                    break
                last_failed_action = action_sig
                continue

            last_failed_action = None
            if tool == "focus_window":
                wid = (action.get("args") or {}).get("window_id")
                if wid:
                    target_wid = str(wid)
            elif tool == "open_app" and not dry_run:
                time.sleep(1.0)
                after_windows = list_open_windows(dry_run=False)
                new_win = next((w for w in after_windows if w.get("id") not in before_ids), None)
                if new_win:
                    target_wid = str(new_win["id"])
            else:
                time.sleep(0.3)
        else:
            print(f"[GUARD] Reached MAX_STEPS ({config.MAX_STEPS}).")

        if session_state is not None:
            session_state["history"] = history[-12:]
            session_state["window_id"] = target_wid
    finally:
        ks.stop()


def main() -> None:
    if len(sys.argv) > 1:
        run_instruction(" ".join(sys.argv[1:]))
        return

    mode = "DRY-RUN" if config.DRY_RUN else "LIVE - Gemini 2.5 Flash"
    print(f"Windows Desktop Agent ({mode})")
    print("Type a command (or 'exit' to quit). Press Esc or Ctrl+C anytime to halt.")
    session_state: dict = {"history": [], "window_id": None}
    while True:
        try:
            cmd = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not cmd or cmd.lower() in ("exit", "quit"):
            break
        run_instruction(cmd, session_state=session_state)


if __name__ == "__main__":
    main()
