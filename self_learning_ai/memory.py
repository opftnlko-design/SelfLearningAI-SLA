"""JSON persistence for the AI's learned memory."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any


def default_path() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "brain.json"


def new_state(bot_name: str = "Nova") -> dict[str, Any]:
    return {
        "bot": {"name": bot_name, "personality": "curious"},
        "created": time.time(),
        "updated": time.time(),
        "vocab": {},
        "bigrams": {},
        "trigrams": {},
        "associations": {},
        "facts": {},
        "qa": [],
        "user": {"name": None, "traits": []},
        "stats": {
            "user_messages": 0,
            "replies": 0,
            "qa_learned": 0,
            "facts_learned": 0,
            "traits_learned": 0,
            "web_searches": 0,
            "parameters": 0,
            "reflections": 0,
            "turns_since_reflection": 0,
            "exports": 0,
        },
        "meta": {"version": "1.0.0", "last_export": None},
    }


class BrainStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else default_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return new_state()
        try:
            text = self.path.read_text(encoding="utf-8")
            state = json.loads(text)
            if not isinstance(state, dict):
                raise ValueError("brain root is not an object")
            default = new_state()
            for key, value in default.items():
                state.setdefault(key, value)
                if isinstance(value, dict) and isinstance(state[key], dict):
                    for subkey, subvalue in value.items():
                        state[key].setdefault(subkey, subvalue)
            return state
        except Exception:
            backup = self.path.with_suffix(".corrupt.json")
            try:
                shutil.copy2(self.path, backup)
            except Exception:
                pass
            return new_state()

    def save(self, state: dict[str, Any]) -> None:
        state["updated"] = time.time()
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        bak = self.path.with_suffix(".bak")
        if self.path.exists():
            try:
                shutil.copy2(self.path, bak)
            except Exception:
                pass
        os.replace(tmp, self.path)

    def export_state(self, state: dict[str, Any], path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, out)
        return out
