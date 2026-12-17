"""Portable configuration for the Lightweight Windows Desktop Agent."""

import os
from pathlib import Path

# Base paths (100% relative for machine independence)
BASE_DIR = Path(__file__).resolve().parent
SANDBOX_DIR = BASE_DIR / "sandbox"

def _load_env_key(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{name}="):
                return line.split("=", 1)[1].strip()
    return ""

GEMINI_API_KEY = _load_env_key("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-2.5-flash"

# Safety & Execution Mode
DRY_RUN = False  # Live OS actions enabled (Esc / Ctrl+C to halt)
MAX_STEPS = 10
ACTION_TIMEOUT_SEC = 5.0

# Hotkeys
KILL_SWITCH_KEY = "esc"
PTT_KEY = "f9"  # Reserved for Step 5 (Push-to-Talk)

# Friendly name -> executable shortcuts for common office/user apps
APP_ALIASES = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "files": "explorer.exe",
    "edge": "msedge.exe",
    "chrome": "chrome.exe",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe",
}

# Block administrative, registry, and low-level system tools
BLOCKED_ADMIN_APPS = {
    "regedit.exe",
    "reg.exe",
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "diskpart.exe",
    "bcdedit.exe",
    "format.com",
    "mmc.exe",
    "taskkill.exe",
}

# Risky action keywords requiring explicit y/n confirmation
RISKY_KEYWORDS = (
    "delete",
    "remove",
    "close",
    "discard",
    "send",
    "submit",
    "run",
    "admin",
)

# Gemini Free API settings (Primary Brain)
# Key loaded from .env or GEMINI_API_KEY environment variable
