from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class StateData:
    """Last processed file position."""

    last_path: Optional[str]
    last_mtime: Optional[float]

    @property
    def has_position(self) -> bool:
        return self.last_path is not None


class StateManager:
    """Persist the resume position in a compact JSON file."""

    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path

    def load(self) -> StateData:
        if not self.state_path.exists():
            return StateData(last_path=None, last_mtime=None)
        try:
            with self.state_path.open("r", encoding="utf-8") as fh:
                payload = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            logging.warning("Failed to parse state file %s: %s", self.state_path, exc)
            return StateData(last_path=None, last_mtime=None)
        return StateData(
            last_path=payload.get("last_path"),
            last_mtime=payload.get("last_mtime"),
        )

    def save(self, last_path: str, last_mtime: float) -> None:
        data = {"last_path": last_path, "last_mtime": last_mtime}
        try:
            with self.state_path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, separators=(",", ":"))
        except OSError as exc:
            logging.error("Failed to write state file %s: %s", self.state_path, exc)

    def clear(self) -> None:
        try:
            if self.state_path.exists():
                self.state_path.unlink()
        except OSError as exc:
            logging.warning("Failed to remove state file %s: %s", self.state_path, exc)


class ResumeGuard:
    """Skip files until the walk reaches the stored resume location."""

    def __init__(self, state: StateData) -> None:
        self.state = state
        self.reached = not state.has_position

    def should_process(self, candidate: str, mtime: float) -> bool:
        if self.reached:
            return True
        assert self.state.last_path is not None
        if candidate < self.state.last_path:
            return False
        if candidate == self.state.last_path:
            if self.state.last_mtime is not None and abs(mtime - self.state.last_mtime) < 1e-6:
                return False
        self.reached = True
        return True
