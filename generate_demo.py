"""Rebuild the bundled synthetic data for the original 15 machines."""

import csv
from datetime import datetime, timedelta
from random import Random
from config import BASE, MACHINES

rng = Random(84)
for i, machine in enumerate(MACHINES):
    with (BASE / "demo" / f"{machine}.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["start", "end", "state", "cycle_id", "info"])
        t = datetime(2026, 8, 10)
        for h in range(192):
            source = [0, 1, 6, 10, 12, 13, 14][h % 7]
            if h == 182:
                source = 0
            lag = min(abs(i - source) * 16, 200)
            state = "ERROR" if i == source else ("STARVED" if i > source else "BLOCKED")
            length = rng.randint(230, 540)
            spans = [
                (480, "RUNNING"),
                (60, "TRANSFER_IN"),
                (240 + lag, "RUNNING"),
                (length, state),
                (40, "TRANSFER_OUT"),
                (rng.randint(50, 380), "IDLE"),
                (90, "MAINTENANCE" if i == (h % 15) else "LOADING"),
            ]
            spans += [
                (
                    3600 - sum(x for x, _ in spans),
                    "INSPECTION" if i in (1, 13) else "RUNNING",
                )
            ]
            for seconds, label in spans:
                end = t + timedelta(seconds=seconds)
                writer.writerow([t, end, label, h + 1, "Sample interval"])
                t = end
