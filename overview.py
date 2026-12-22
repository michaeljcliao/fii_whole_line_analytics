"""Display-only aggregation. All analytics use the original intervals."""
import numpy as np
import pandas as pd


def bucket_seconds(a, b):
    hours = (b - a).total_seconds() / 3600
    for limit, seconds in [(2, 0), (8, 10), (24, 60), (168, 300), (744, 1800)]:
        if hours <= limit:
            return seconds
    return max(1, int(np.ceil(hours / 2048))) * 3600


def covered(group, edges):
    """Duration per bucket using cumulative coverage of disjoint intervals."""
    starts = group.start_time.array.as_unit("ns").asi8
    ends = group.end_time.array.as_unit("ns").asi8
    idx = starts.searchsorted(edges, side="right") - 1
    cumulative = np.cumsum(ends - starts)
    values = np.where(idx < 0, 0, cumulative[idx] - np.maximum(0, ends[idx] - edges))
    return np.diff(values)


def overview(view, counts, a, b, seconds):
    edges = np.r_[np.arange(a.value, b.value, seconds * 10**9, dtype="int64"), b.value]
    widths = np.diff(edges)
    lanes = []
    for machine, group in view.groupby("machine", sort=False):
        states, durations = zip(*(
            (state, covered(part, edges)) for state, part in group.groupby("state", sort=False)
        ))
        # Keep unobserved gaps distinct from explicit UNKNOWN intervals.
        durations = np.vstack((*durations, widths - np.sum(durations, axis=0)))
        winner = durations.argmax(axis=0)
        cuts = np.r_[0, np.flatnonzero(np.diff(winner)) + 1, len(winner)]
        for i, j in zip(cuts[:-1], cuts[1:]):
            if winner[i] < len(states):
                lanes.append(dict(machine=machine, state=states[winner[i]],
                                  start_time=int(edges[i] // 10**6),
                                  end_time=int(edges[j] // 10**6)))

    # Integrate the exact step function, including a partial final bucket.
    starts = counts.start_time.array.as_unit("ns").asi8
    idx = starts.searchsorted(edges, side="right") - 1
    weights = np.diff(np.r_[starts, b.value]) / 1e9
    means = {"start_time": edges[:-1] // 10**6}
    for key in counts.drop(columns=["start_time", "end_time", "duration_seconds"]):
        values = counts[key].to_numpy()
        integral = np.r_[0., np.cumsum(values * weights)]
        at_edges = integral[idx] + values[idx] * ((edges - starts[idx]) / 1e9)
        means[key] = np.round(np.diff(at_edges) / (widths / 1e9), 5)
    return lanes, pd.DataFrame(means)
