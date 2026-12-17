"""Step 1 Verification: Environment, RAM, Active Window, and Kill-Switch Harness."""

import ctypes
import subprocess
import sys
import time

import config
from safety import KillSwitch


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_free_ram_gb() -> float:
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    return stat.ullAvailPhys / (1024**3)


def get_active_window_title() -> str:
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def main() -> None:
    print(f"Python: {sys.version.split()[0]}")
    print(f"Free RAM: {get_free_ram_gb():.2f} GB")
    print(f"Active Window: {get_active_window_title()!r}")
    print(f"Sandbox Dir: {config.SANDBOX_DIR}")
    print(f"Dry-Run Mode: {config.DRY_RUN}")

    ks = KillSwitch()
    ks.start()
    try:
        if "--live" in sys.argv:
            print("[LIVE] Launching notepad.exe (press Esc or Ctrl+C to halt & close)...")
            proc = subprocess.Popen(["notepad.exe"])
            ks.track_pid(proc.pid)
        else:
            print("[DRY-RUN] Would launch notepad.exe (pass --live to test real launch).")

        print("Kill-switch armed. Waiting 3s (or press Esc / Ctrl+C)...")
        for _ in range(30):
            if ks.triggered:
                break
            time.sleep(0.1)
        print("Step 1 verification finished cleanly.")
    finally:
        ks.stop()


if __name__ == "__main__":
    main()
