# Lightweight Windows Desktop Agent (v2)

A portable, low-RAM, closed-loop Windows desktop automation agent powered by **Windows UI Automation (`agent-desktop.exe`)** and **Gemini 2.5 Flash**, designed to run smoothly on low-spec office laptops (e.g., Intel Core i3 + 8 GB RAM, no GPU).

---

## 1. Architecture Overview

The agent runs in a **closed-loop Observe → Decide → Execute → Verify** cycle:

```text
[User Goal (GUI or CLI)]
        │
        ▼
[ui_inspector.py] ──(agent-desktop.exe list-windows & snapshot)──► Pruned UI Tree (@ref_id)
        │                                                                   │
        └──────────────────────────────► [brain_fg270m.py (Gemini 2.5 Flash)]
                                                    │
                                            Strict JSON Tool Call
                                                    │
                                                    ▼
[safety.py (Kill-Switch & Admin Guard)] ──► [executor.py] ──► Windows OS / Apps
        ▲                                                                   │
        └────────────────────── Loop until "done" or MAX_STEPS ─────────────┘
```

### Design Principles
- **Accessibility Tree First (Zero Screenshots / VLMs)**: Uses `agent-desktop.exe` to read structured UIA JSON (`@ref_id`, `role`, `name`, `value`, `available_actions`) instead of full-screen images.
- **Closed-Loop Reasoning**: Gemini receives the full user goal, `open_windows`, the active window's pruned `elements`, and `history` on every turn, allowing multi-step recovery and verification.
- **Portable & Machine-Independent**: All paths derive from `config.BASE_DIR` (`Path(__file__).resolve().parent`), dependencies live inside `.venv/`, and `bin/` holds portable binaries.
- **Safety by Default**: Blocks administrative/registry tools (`BLOCKED_ADMIN_APPS`), enforces `MAX_STEPS`, halts on repeated identical failures, and supports an emergency `Esc` / `Ctrl+C` kill-switch that terminates agent-launched processes.

---

## 2. Repository Structure & File Guide

| File | Purpose | Key Symbols / Responsibilities |
| :--- | :--- | :--- |
| `Start-Agent.bat` | One-click GUI launcher | Launches `gui.py` using `.venv\Scripts\pythonw.exe` |
| `gui.py` | Floating Tkinter desktop UI | `AgentGUI`, maintains `session_state` (`history`, `window_id`) across commands, captures stdout/stderr |
| `main.py` | Closed-loop orchestrator & CLI | `run_instruction(goal, dry_run, session_state)` — runs the `MAX_STEPS` loop, tracks new windows, handles failure guards |
| `brain_fg270m.py` | LLM client (Gemini 2.5 Flash) | `SYSTEM_PROMPT`, `decide_next_action()`, `_fallback_rule_based()` (for `DRY_RUN=True`) |
| `ui_inspector.py` | UIA tree reader & pruner | `find_agent_desktop()`, `list_open_windows()`, `prune_elements()`, `get_ui_snapshot()` |
| `executor.py` | Deterministic tool runner | `SUPPORTED_TOOLS`, `execute_action()` — validates `@ref_id` / admin blocklist and invokes `agent-desktop.exe` or `pynput` |
| `safety.py` | Guardrails & kill-switch | `KillSwitch` (`Esc` + `Ctrl+C`, PID cleanup on trigger), `requires_confirmation()`, `confirm_action()` |
| `config.py` | Central configuration | `DRY_RUN`, `MAX_STEPS`, `ACTION_TIMEOUT_SEC`, `APP_ALIASES`, `BLOCKED_ADMIN_APPS`, `RISKY_KEYWORDS`, `GEMINI_MODEL`, `.env` loader |
| `setup.ps1` | Portable environment installer | Creates `.venv`, installs `requirements.txt`, creates `sandbox/` |
| `requirements.txt` | Python dependencies | Only `pynput>=1.7.6` (uses Python stdlib for HTTP, JSON, Tkinter, subprocess) |
| `task_queue.py` | Legacy step-splitter (unused in v2) | Retained from v1 single-step pipeline; v2 uses full-goal closed-loop planning in `main.py` |
| `step1_verify.py`–`step4_verify.py` | Modular step verification scripts | Independent unit/smoke checks for environment, pruning, executor, and pipeline |
| `bin/agent-desktop.exe` | Rust UIA engine (gitignored) | External binary (`vercel-labs/agent-desktop`) for `list-windows`, `snapshot`, `click`, `type`, `press`, `focus-window`, `scroll` |
| `.env` | API secret (gitignored) | Stores `GEMINI_API_KEY=...` |

---

## 3. Tool JSON Contract (LLM ↔ Executor)

`brain_fg270m.py` instructs Gemini 2.5 Flash to return **only** JSON matching `{"tool": "<name>", "args": {...}}`.

| Tool | Args Schema | Behavior in `executor.py` |
| :--- | :--- | :--- |
| `open_app` | `{"app": "calc.exe"}` | Resolves `APP_ALIASES`, checks `BLOCKED_ADMIN_APPS`, launches via `subprocess.Popen(..., shell=True)`, tracks PID |
| `focus_window` | `{"window_id": "w-123"}` *(or `title_contains` / `app`)* | Runs `agent-desktop.exe focus-window` |
| `click_element` | `{"ref_id": "@s...:e..."}` | Validates `ref_id` exists in current snapshot, runs `agent-desktop.exe click` (falls back to `--headed click`) |
| `type_text` | `{"ref_id": "@s...:e..." (optional), "text": "...", "press_enter": bool}` | Uses `agent-desktop.exe type` if `ref_id` is valid; otherwise focuses `window_id` and types via `pynput` |
| `press_key` | `{"key": "return" \| "ctrl+s" \| ...}` | Focuses `window_id`, runs `agent-desktop.exe --headed press` (with `pynput` fallback) |
| `scroll` | `{"ref_id": "@s...:e...", "direction": "down" \| "up", "amount": 3}` | Runs `agent-desktop.exe scroll` |
| `done` | `{"summary": "..."}` | Terminates the closed loop cleanly |

---

## 4. `agent-desktop.exe` JSON Expectations

`ui_inspector.py` expects `agent-desktop.exe` v2.7+ envelope format:
- `list-windows`: returns `{"ok": true, "data": [{"id", "title", "app_name", "is_focused", "minimized", "visible"}]}`.
  - Automatically skips `"Windows Desktop Agent"` (`SELF_WINDOW_TITLE`) so the agent never inspects its own GUI.
- `snapshot -i --compact --max-depth 7 --window-id <id>`: returns `{"ok": true, "data": {"app", "window": {"id", "title"}, "tree": {...}}}`.
  - `prune_elements()` filters out nodes missing `ref_id`, disabled/offscreen nodes, and non-interactive roles (matching lowercase UIA roles and `"Click"`/`"SetValue"` actions), capping at `60` elements.

---

## 5. Setup on Any New Windows 10/11 Machine

1. Copy the `windows_agent/` folder to the target machine.
2. Place `agent-desktop.exe` (from `vercel-labs/agent-desktop`) inside `windows_agent/bin/` (or on `PATH`).
3. Create `windows_agent/.env` containing:
   ```env
   GEMINI_API_KEY=your_google_ai_studio_key
   ```
4. Run the portable installer:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\setup.ps1
   ```
5. Launch via **double-clicking `Start-Agent.bat`** (GUI) or via CLI:
   ```powershell
   .\.venv\Scripts\python.exe main.py "open notepad and write hello"
   ```

---

## 6. Safety & Guardrails

- **Admin/Registry Blocklist**: `config.BLOCKED_ADMIN_APPS` blocks `regedit.exe`, `reg.exe`, `cmd.exe`, `powershell.exe`, `pwsh.exe`, `diskpart.exe`, `bcdedit.exe`, `format.com`, `mmc.exe`, and `taskkill.exe`.
- **Emergency Kill-Switch**: Pressing `Esc` (global via `pynput`) or `Ctrl+C` sets `KillSwitch.triggered` and terminates all PIDs launched during the run. On normal completion (`triggered == False`), launched apps remain open.
- **Loop & Failure Guards**: Caps runs at `MAX_STEPS = 10` and halts if the exact same failing action repeats consecutively.
- **Dry-Run Mode**: Set `DRY_RUN = True` in `config.py` to test without modifying OS state.

---

## 7. Notes for Future Developers & AI Coding Agents

- **Adding a new tool**:
  1. Add the tool name to `SUPPORTED_TOOLS` and implement its branch in `execute_action()` in `executor.py`.
  2. Document its exact JSON schema in `SYSTEM_PROMPT` inside `brain_fg270m.py`.
- **Adding app shortcuts**: Add entries to `config.APP_ALIASES` (normal user apps not in `BLOCKED_ADMIN_APPS` work even without an alias).
- **Important threading note**: `gui.py` runs `run_instruction()` in a background `threading.Thread`. Any signal handling in `safety.py` must tolerate non-main threads (`ValueError` catch on `signal.signal`).
- **Git hygiene**: `.gitignore` excludes `.venv/`, `bin/`, `models/`, `sandbox/`, `__pycache__/`, and `.env` so secrets and large binaries are never committed.
