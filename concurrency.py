import pandas as pd
import numpy as np
from collections import defaultdict, Counter


def calculate_concurrent_utilization(
    view, machine_order, start, end, running_states, active_states, disruption_states
):
    changes = defaultdict(list)
    changes[start]
    changes[end]
    for r in view.itertuples(index=False):
        changes[r.start_time].append((r.machine, r.state, 1))
        changes[r.end_time].append((r.machine, r.state, -1))

    def category(s):
        if s is None or s == "UNKNOWN":
            return "unknown"
        if s in running_states:
            return "running"
        if s in active_states:
            return "other_active"
        if s == "BLOCKED":
            return "blocked"
        if s == "STARVED":
            return "starved"
        if s in disruption_states:
            return "disrupted"
        return "other_known"

    current = {}
    rows = []
    keys = [
        "running",
        "other_active",
        "blocked",
        "starved",
        "disrupted",
        "other_known",
        "unknown",
    ]
    times = sorted(changes)
    for t, u in zip(times, times[1:]):
        for m, s, delta in sorted(changes[t], key=lambda x: x[2]):
            if delta == -1:
                current.pop(m, None)
            else:
                current[m] = s
        count = Counter(category(current.get(m)) for m in machine_order)
        rows.append(
            dict(
                start_time=t,
                end_time=u,
                duration_seconds=(u - t).total_seconds(),
                **{k: count[k] for k in keys}
            )
        )
    return pd.DataFrame(rows)


def summarize_concurrent(concurrent, n_machines):
    w = concurrent.duration_seconds
    observed = n_machines - concurrent.unknown
    full = concurrent.unknown.eq(0)
    observed_seconds = (observed * w).sum()
    full_seconds = w[full].sum()
    return pd.DataFrame(
        [
            dict(
                observed_machine_minutes=observed_seconds / 60,
                running_pct=(
                    100 * (concurrent.running * w).sum() / observed_seconds
                    if observed_seconds
                    else np.nan
                ),
                active_pct=(
                    100
                    * ((concurrent.running + concurrent.other_active) * w).sum()
                    / observed_seconds
                    if observed_seconds
                    else np.nan
                ),
                fully_observed_pct=100 * full_seconds / w.sum() if w.sum() else np.nan,
                widespread_blocked_minutes=w[
                    full & (concurrent.blocked > n_machines / 2)
                ].sum()
                / 60,
                widespread_blocked_pct=(
                    100
                    * w[full & (concurrent.blocked > n_machines / 2)].sum()
                    / full_seconds
                    if full_seconds
                    else np.nan
                ),
            )
        ]
    )
