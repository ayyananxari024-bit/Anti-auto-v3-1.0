"""Lightweight Tkinter GUI for the Windows Desktop Agent."""

import contextlib
import io
import threading
import tkinter as tk
from tkinter import scrolledtext

import config
from main import run_instruction


class AgentGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Windows Desktop Agent")
        self.root.geometry("480x320")
        self.root.attributes("-topmost", True)
        self.session_state: dict = {"history": [], "window_id": None}

        top = tk.Frame(root, padx=10, pady=8)
        top.pack(fill=tk.X)

        self.entry = tk.Entry(top, font=("Segoe UI", 10))
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.entry.bind("<Return>", lambda _: self.on_run())

        self.run_btn = tk.Button(top, text="Run", width=8, command=self.on_run)
        self.run_btn.pack(side=tk.LEFT)

        self.log = scrolledtext.ScrolledText(root, height=13, font=("Consolas", 9), state=tk.DISABLED)
        self.log.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        mode = "DRY-RUN" if config.DRY_RUN else "LIVE - Gemini 2.5 Flash"
        self.append_log(f"Ready ({mode}). Type a command and press Enter.\nPress Esc anytime to halt.")

    def append_log(self, text: str) -> None:
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def on_run(self) -> None:
        cmd = self.entry.get().strip()
        if not cmd:
            return
        self.entry.delete(0, tk.END)
        self.run_btn.configure(state=tk.DISABLED)
        self.append_log(f"\n> {cmd}")

        def worker() -> None:
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    run_instruction(cmd, dry_run=config.DRY_RUN, session_state=self.session_state)
                out = buf.getvalue().strip()
                if out:
                    self.root.after(0, lambda: self.append_log(out))
            except Exception as exc:
                self.root.after(0, lambda: self.append_log(f"[Error] {exc}"))
            finally:
                self.root.after(0, lambda: self.run_btn.configure(state=tk.NORMAL))

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    AgentGUI(root)
    root.mainloop()
