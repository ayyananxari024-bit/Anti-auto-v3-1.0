"""Step 2 Verification: Accessibility Tree Reader & Pruner."""

import json
import time

from ui_inspector import find_agent_desktop, get_ui_snapshot


def main() -> None:
    cli = find_agent_desktop()
    print(f"agent-desktop on PATH: {cli or 'Not installed (using dry-run snapshot)'}")

    t0 = time.perf_counter()
    snapshot = get_ui_snapshot(dry_run=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    print(f"Pruned snapshot in {elapsed_ms:.1f} ms:")
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
