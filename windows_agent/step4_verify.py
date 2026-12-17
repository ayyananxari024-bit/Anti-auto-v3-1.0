"""Step 4 Verification: FunctionGemma 270M + Step Queue."""

from brain_fg270m import decide_next_action
from executor import execute_action
from safety import KillSwitch
from task_queue import TaskQueue
from ui_inspector import get_ui_snapshot


def run_command_test(instruction: str) -> None:
    print(f"\n--- Instruction: {instruction!r} ---")
    queue = TaskQueue.from_instruction(instruction)
    ks = KillSwitch()
    snapshot = get_ui_snapshot(dry_run=True)

    while not queue.is_complete:
        step = queue.active_step
        assert step is not None
        action = decide_next_action(step, queue.history, snapshot, dry_run=True)
        ok, msg = execute_action(action, snapshot, ks, dry_run=True)
        print(f"Step: {step!r} -> {action} -> ok={ok} ({msg})")
        queue.mark_done(msg)


def main() -> None:
    run_command_test("open notepad")
    run_command_test("open notepad, type hello world, and click File")


if __name__ == "__main__":
    main()
