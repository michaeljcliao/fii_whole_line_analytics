import pandas as pd
from config import DISPLAY_TZ
from data_loader import parse_timestamp


def clip_intervals(df, start, end):
    if end <= start:
        raise ValueError("End must be after start")
    out = df.loc[(df.end_time > start) & (df.start_time < end)].copy()
    out["plot_start"] = out.start_time.clip(lower=start)
    out["plot_end"] = out.end_time.clip(upper=end)
    out["visible_seconds"] = (out.plot_end - out.plot_start).dt.total_seconds()
    return out


def analysis_window(df, start=None, end=None):
    start = df.start_time.min() if start is None else parse_timestamp(start, DISPLAY_TZ)
    end = df.end_time.max() if end is None else parse_timestamp(end, DISPLAY_TZ)
    view = clip_intervals(df, start, end)
    view["left_clipped"] = view.start_time < start
    view["right_clipped"] = view.end_time > end
    view["original_start"], view["original_end"] = view.start_time, view.end_time
    view["start_time"], view["end_time"] = view.plot_start, view.plot_end
    view["duration_seconds"] = view.visible_seconds
    return view, start, end


def merge_ranges(ranges):
    result = []
    for a, b in sorted(ranges):
        if result and a <= result[-1][1]:
            result[-1] = (result[-1][0], max(b, result[-1][1]))
        else:
            result.append((a, b))
    return result


def ranges_for(df, states=None):
    if states is not None:
        df = df[df.state.isin(states)]
    return merge_ranges(zip(df.start_time, df.end_time))


def seconds(ranges):
    return sum((b - a).total_seconds() for a, b in ranges)


def intersect_ranges(a, b):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        left, right = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if left < right:
            out.append((left, right))
        if a[i][1] <= b[j][1]:
            i += 1
        else:
            j += 1
    return out


def extract_episodes(view, states, min_seconds=0, prefix="E", separate_states=False):
    rows = []
    groups = view[view.state.isin(states)].groupby("machine", sort=False)
    for machine, group in groups:
        current = None
        for r in group.sort_values("start_time").itertuples():
            if (
                current is not None
                and r.start_time == current["end_time"]
                and (not separate_states or r.state in current["states"])
            ):
                current["end_time"] = r.end_time
                current["states"].add(r.state)
                current["right_clipped"] = r.right_clipped
            else:
                current = dict(
                    machine=machine,
                    start_time=r.start_time,
                    end_time=r.end_time,
                    states={r.state},
                    left_clipped=r.left_clipped,
                    right_clipped=r.right_clipped,
                )
                rows.append(current)
    cols = [
        "event_id",
        "machine",
        "start_time",
        "end_time",
        "states",
        "left_clipped",
        "right_clipped",
        "duration_seconds",
    ]
    out = []
    for r in rows:
        duration = (r["end_time"] - r["start_time"]).total_seconds()
        if duration >= min_seconds:
            out.append(
                dict(
                    r,
                    event_id=f"{prefix}{len(out)+1:05d}",
                    duration_seconds=duration,
                    states=" / ".join(sorted(r["states"])),
                )
            )
    return pd.DataFrame(out, columns=cols)
