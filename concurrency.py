import pandas as pd
import numpy as np



def calculate_concurrent_utilization(
    view, machine_order, start, end, running_states, active_states, disruption_states
):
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

    keys = [
        "running",
        "other_active",
        "blocked",
        "starved",
        "disrupted",
        "other_known",
        "unknown",
    ]
    # Apply simultaneous transitions together. Gaps count as unknown.
    starts = view.start_time.array.as_unit("ns").asi8
    ends = view.end_time.array.as_unit("ns").asi8
    times, indices = np.unique(
        np.concatenate((starts, ends, [start.value, end.value])), return_inverse=True
    )
    codes = view.state.map({s: keys.index(category(s)) for s in view.state.unique()})
    changes = np.zeros((len(times), len(keys)), dtype=np.int32)
    np.add.at(changes, (indices[:len(view)], codes), 1)
    np.add.at(changes, (indices[len(view):-2], codes), -1)
    totals = changes[:-1].cumsum(axis=0, dtype=np.int32)
    totals[:, -1] = len(machine_order) - totals[:, :-1].sum(axis=1)
    result = pd.DataFrame(totals, columns=keys)
    result["start_time"] = pd.to_datetime(times[:-1], utc=True)
    result["end_time"] = pd.to_datetime(times[1:], utc=True)
    result["duration_seconds"] = np.diff(times) / 1e9
    return result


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
