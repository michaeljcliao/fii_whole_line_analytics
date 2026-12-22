from threading import Lock
import pandas as pd
from config import BASE, CFG, MACHINES
from data_loader import load_machine_csv

_cache = {}
_lock = Lock()


def machine_path(name, settings):
    return BASE / "demo" / f"{name}.csv" if CFG["demo"] else BASE / settings["path"]


def signature():
    keys = []
    for name, settings in MACHINES.items():
        stat = machine_path(name, settings).stat()
        keys.append((stat.st_mtime_ns, stat.st_size))
    return tuple(keys)


def read_line(names=None, start=None, end=None):
    available = []
    frames, errors = [], []
    with _lock:
        for name, settings in MACHINES.items():
            if names is not None and name not in names:
                continue
            path = machine_path(name, settings)
            try:
                stat = path.stat()
                key = (stat.st_mtime_ns, stat.st_size)
                if name not in _cache or _cache[name][0] != key:
                    frame = load_machine_csv(
                        name, dict(settings, path=path), CFG["state_aliases"]
                    )
                    _cache[name] = key, frame
                frame = _cache[name][1]
                available.append(name)
                # Validated non-overlapping intervals have sorted ends too.
                lo = frame.end_time.searchsorted(start, "right") if start is not None else 0
                hi = frame.start_time.searchsorted(end) if end is not None else len(frame)
                frames.append(frame.iloc[lo:hi])
            except Exception as exc:
                errors.append(f"{name} — {exc}")
    if not frames:
        raise ValueError("No usable CSV files. " + " | ".join(errors))
    result = pd.concat(frames, ignore_index=True)
    result.attrs["available"] = available
    return result, errors
