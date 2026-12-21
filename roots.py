import pandas as pd
import numpy as np
from bisect import bisect_left, bisect_right


def trace_disruption_propagation(disruptions, waits, stages, max_lag_seconds=300):
    rows = []
    source_rows = list(disruptions.sort_values("start_time").itertuples(index=False))
    starts = [d.start_time for d in source_rows]
    lag_limit = pd.Timedelta(seconds=max_lag_seconds)
    for w in waits.itertuples(index=False):
        if w.left_clipped:
            continue
        for d in source_rows[
            bisect_left(starts, w.start_time - lag_limit) : bisect_right(
                starts, w.start_time
            )
        ]:
            if d.left_clipped or stages[d.machine] == stages[w.machine]:
                continue
            expected = "BLOCKED" if stages[w.machine] < stages[d.machine] else "STARVED"
            if w.states != expected:
                continue
            lag = (w.start_time - d.start_time).total_seconds()
            if not 0 <= lag <= max_lag_seconds or d.end_time <= w.start_time:
                continue
            overlap = (min(d.end_time, w.end_time) - w.start_time).total_seconds()
            rows.append(
                dict(
                    wait_id=w.event_id,
                    event_id=d.event_id,
                    source=d.machine,
                    target=w.machine,
                    source_states=d.states,
                    wait_state=w.states,
                    source_start=d.start_time,
                    source_end=d.end_time,
                    wait_start=w.start_time,
                    wait_end=w.end_time,
                    lag_seconds=lag,
                    overlap_seconds=overlap,
                )
            )
    cols = [
        "wait_id",
        "event_id",
        "source",
        "target",
        "source_states",
        "wait_state",
        "source_start",
        "source_end",
        "wait_start",
        "wait_end",
        "lag_seconds",
        "overlap_seconds",
    ]
    return pd.DataFrame(rows, columns=cols)


def select_root_candidates(candidates, waits):
    cols = list(candidates.columns) + [
        "candidate_count",
        "attribution",
        "credited_seconds",
    ]
    rows = []
    for wait_id, group in candidates.groupby("wait_id"):
        group = group.sort_values(
            ["overlap_seconds", "lag_seconds", "event_id"],
            ascending=[False, True, True],
        )
        best = group.iloc[0]
        tied = group[
            (group.overlap_seconds == best.overlap_seconds)
            & (group.lag_seconds == best.lag_seconds)
        ]
        status = (
            "tie — unassigned"
            if len(tied) > 1
            else ("multiple — provisional" if len(group) > 1 else "single candidate")
        )
        rows.append(
            dict(
                best,
                candidate_count=len(group),
                attribution=status,
                credited_seconds=0 if len(tied) > 1 else best.overlap_seconds,
            )
        )
    selected = pd.DataFrame(rows, columns=cols)
    unmatched = waits[~waits.event_id.isin(selected.wait_id)].copy()
    unmatched["reason"] = np.where(
        unmatched.left_clipped,
        "Onset outside window",
        "No direction/time-consistent candidate",
    )
    return selected, unmatched


def summarize_root_events(disruptions, selected):
    stats = (
        selected[selected.credited_seconds > 0]
        .groupby("event_id")
        .agg(
            affected_machines=("target", "nunique"),
            credited_seconds=("credited_seconds", "sum"),
            median_lag_seconds=("lag_seconds", "median"),
            competing_waits=("candidate_count", lambda s: (s > 1).sum()),
        )
    )
    out = disruptions.merge(stats, on="event_id", how="left")
    for c in ["affected_machines", "credited_seconds", "competing_waits"]:
        out[c] = pd.to_numeric(out[c]).fillna(0)
    out["direct_minutes"] = out.duration_seconds / 60
    out["credited_machine_minutes"] = out.credited_seconds / 60
    return out.sort_values("credited_machine_minutes", ascending=False)
