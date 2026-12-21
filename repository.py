from threading import Lock
import pandas as pd
from config import BASE, CFG, MACHINES
from data_loader import load_machine_csv

_cache = {}
_lock = Lock()


def read_line():
    frames, errors = [], []
    with _lock:
        for name, settings in MACHINES.items():
            path = (
                BASE / "demo" / f"{name}.csv"
                if CFG["demo"]
                else BASE / settings["path"]
            )
            try:
                stat = path.stat()
                key = (stat.st_mtime_ns, stat.st_size)
                if name not in _cache or _cache[name][0] != key:
                    frame = load_machine_csv(
                        name, dict(settings, path=path), CFG["state_aliases"]
                    )
                    _cache[name] = key, frame
                frames.append(_cache[name][1])
            except Exception as exc:
                errors.append(f"{name} — {exc}")
    if not frames:
        raise ValueError("No usable CSV files. " + " | ".join(errors))
    return pd.concat(frames, ignore_index=True), errors
