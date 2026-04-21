"""Settings persistence.

Single JSON file at ~/Library/Application Support/handsfree-menubar/settings.json.
Load on boot, save on change. No database, no cloud — disk.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Dict

SETTINGS_DIR = Path(os.path.expanduser(
    "~/Library/Application Support/handsfree-menubar"
))
SETTINGS_FILE = SETTINGS_DIR / "settings.json"

DEFAULTS: Dict[str, Any] = {
    "enabled": False,                # master on/off (off at first launch)
    "cursor_source": "finger",       # finger | head | off
    "click_gesture": "brow",         # brow | blink | off
    "cursor_sensitivity": 0.7,       # 0.1 – 2.0
    "target_fps": 15,                # detection FPS cap
    "camera_name_hint": "MacBook",   # pick built-in cam, not Continuity
}

_lock = threading.Lock()
_cache: Dict[str, Any] = {}


def load() -> Dict[str, Any]:
    global _cache
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    if SETTINGS_FILE.exists():
        try:
            with SETTINGS_FILE.open() as f:
                data = json.load(f)
            merged = {**DEFAULTS, **data}
        except Exception:
            merged = dict(DEFAULTS)
    else:
        merged = dict(DEFAULTS)
    with _lock:
        _cache = merged
    save()
    return dict(_cache)


def get(key: str, default: Any = None) -> Any:
    with _lock:
        return _cache.get(key, default if default is not None
                          else DEFAULTS.get(key))


def set(key: str, value: Any) -> None:
    with _lock:
        _cache[key] = value
    save()


def all() -> Dict[str, Any]:
    with _lock:
        return dict(_cache)


def save() -> None:
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        snapshot = dict(_cache)
    tmp = SETTINGS_FILE.with_suffix(".json.tmp")
    with tmp.open("w") as f:
        json.dump(snapshot, f, indent=2)
    tmp.replace(SETTINGS_FILE)
