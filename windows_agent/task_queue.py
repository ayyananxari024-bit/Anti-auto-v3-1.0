"""Lightweight Python step queue for breaking long instructions into single sub-steps."""

import re
from dataclasses import dataclass, field


@dataclass
class TaskQueue:
    steps: list[str]
    current_index: int = 0
    history: list[str] = field(default_factory=list)

    @classmethod
    def from_instruction(cls, instruction: str) -> "TaskQueue":
        parts = [
            p.strip()
            for p in re.split(r"\s*(?:,\s*and\s+|;\s*|\s+and\s+|,\s*)\s*", instruction.strip())
            if p.strip()
        ]
        return cls(steps=parts or [instruction.strip()])

    @property
    def active_step(self) -> str | None:
        if self.current_index < len(self.steps):
            return self.steps[self.current_index]
        return None

    def mark_done(self, outcome: str) -> None:
        step = self.active_step
        if step is not None:
            self.history.append(f"{step} -> {outcome}")
            self.current_index += 1

    @property
    def is_complete(self) -> bool:
        return self.current_index >= len(self.steps)
