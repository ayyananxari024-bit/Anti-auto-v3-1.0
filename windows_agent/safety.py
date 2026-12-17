"""Kill-switch, PID rollback tracker, and risky-action confirmation gate."""

import signal
import subprocess
import threading
from typing import Iterable

from pynput import keyboard

import config


class KillSwitch:
    """Monitors Esc key and Ctrl+C to halt automation and clean up launched PIDs."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._tracked_pids: list[int] = []
        self._lock = threading.Lock()
        self._listener: keyboard.Listener | None = None

    @property
    def triggered(self) -> bool:
        return self._stop_event.is_set()

    def trigger(self, reason: str = "Kill-switch activated") -> None:
        if not self._stop_event.is_set():
            print(f"\n[SAFETY] {reason}. Halting and cleaning up...")
            self._stop_event.set()
            self.cleanup_processes()

    def track_pid(self, pid: int) -> None:
        with self._lock:
            self._tracked_pids.append(pid)

    def cleanup_processes(self) -> None:
        """Terminate any processes launched by this agent."""
        with self._lock:
            pids = list(self._tracked_pids)
            self._tracked_pids.clear()

        for pid in pids:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            except OSError:
                pass

    def start(self) -> None:
        """Start Esc key listener and Ctrl+C signal handler."""
        try:
            signal.signal(signal.SIGINT, lambda *_: self.trigger("Ctrl+C pressed"))
        except ValueError:
            pass  # signal.signal only works in main thread (e.g., CLI), not GUI worker thread

        def on_press(key: keyboard.Key | keyboard.KeyCode | None) -> None:
            if key == keyboard.Key.esc:
                self.trigger("Esc key pressed")

        self._listener = keyboard.Listener(on_press=on_press)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
        if self.triggered:
            self.cleanup_processes()


def requires_confirmation(text: str, keywords: Iterable[str] = config.RISKY_KEYWORDS) -> bool:
    """Return True if text contains any risky keyword."""
    lowered = text.lower()
    return any(kw in lowered for kw in keywords)


def confirm_action(description: str) -> bool:
    """Prompt user for y/n confirmation before risky actions."""
    reply = input(f"[CONFIRM] {description} — proceed? (y/n): ").strip().lower()
    return reply in ("y", "yes")
