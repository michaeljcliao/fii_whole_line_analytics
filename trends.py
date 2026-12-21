import pandas as pd
import numpy as np
from config import DISPLAY_TZ, ACTIVE_STATES, DISRUPTION_STATES, WAIT_STATES

DURATION_COLS = [
    "observed_seconds",
    "total_disruption_seconds",
    "total_wait_seconds",
    "total_active_seconds",
]

METRIC_LABELS = {
    "disruption_pct": "Disruption %",
    "wait_pct": "Wait %",
    "active_pct": "Active %",
}

SHIFT_ORDER = [
    "3rd Shift (00:00–07:00)",
    "1st Shift (07:00–15:30)",
    "2nd Shift (15:30–00:00)",
]

METRIC_COLORS = {
    "disruption_pct": "#FF4545",
    "wait_pct": "#F5AD32",
    "active_pct": "#20C477",
}


def to_ns(values):
    """Convert UTC-aware timestamps to integer nanoseconds."""
    return (
        pd.DatetimeIndex(pd.to_datetime(values, utc=True))
        .tz_localize(None)
        .to_numpy(dtype="datetime64[ns]")
        .astype("int64")
    )


def build_duration_index(df):
    """
    Precompute cumulative state durations for each machine.

    Assumes non-overlapping intervals and timestamps already
    normalized to UTC, as in line_df.
    """
    result = {}

    for machine, g in df.groupby("machine", sort=False):

        g = g.sort_values("start_time").copy()

        starts = to_ns(g["start_time"])
        ends = to_ns(g["end_time"])

        if np.any(ends <= starts):
            raise ValueError(f"{machine}: invalid intervals")

        if np.any(starts[1:] < ends[:-1]):
            raise ValueError(f"{machine}: overlapping intervals")

        durations = (ends - starts) / 1e9

        state_flags = np.column_stack(
            [
                g["state"].ne("UNKNOWN"),
                g["state"].isin(DISRUPTION_STATES),
                g["state"].isin(WAIT_STATES),
                g["state"].isin(ACTIVE_STATES),
            ]
        ).astype(float)

        weighted_durations = durations[:, None] * state_flags

        cumulative = np.vstack(
            [
                np.zeros((1, len(DURATION_COLS))),
                np.cumsum(weighted_durations, axis=0),
            ]
        )

        result[machine] = {
            "starts": starts,
            "ends": ends,
            "flags": state_flags,
            "cumulative": cumulative,
        }

    return result


def cumulative_duration_at(index, timestamps):
    """Calculate accumulated state duration at arbitrary timestamps."""

    t = to_ns(timestamps)

    starts = index["starts"]
    ends = index["ends"]
    flags = index["flags"]
    cumulative = index["cumulative"]

    result = np.zeros((len(t), len(DURATION_COLS)))

    idx = np.searchsorted(starts, t, side="right") - 1
    valid = idx >= 0

    i = idx[valid]

    partial_seconds = (np.minimum(t[valid], ends[i]) - starts[i]) / 1e9

    result[valid] = cumulative[i] + partial_seconds[:, None] * flags[i]

    return result


def calculate_period_stats(
    duration_index,
    machines,
    start_date,
    end_date,
    frequency="Daily",
    by_shift=False,
):
    """
    Calculate duration-weighted machine state percentages.

    The selected end date is inclusive.
    Weeks start on Monday.
    """

    start = pd.Timestamp(start_date).normalize()
    end = pd.Timestamp(end_date).normalize()

    if end < start:
        raise ValueError("End date must be on or after start date.")

    days = pd.date_range(start, end, freq="D")

    # Construct shift boundaries in local Chicago time.
    boundaries = []

    for day in days:

        boundaries.extend(
            [
                day,
                day + pd.Timedelta(hours=7),
                day + pd.Timedelta(hours=15, minutes=30),
            ]
        )

    boundaries.append(end + pd.Timedelta(days=1))

    boundaries = pd.DatetimeIndex(boundaries).tz_localize(DISPLAY_TZ).tz_convert("UTC")

    # Metadata for each shift interval
    shift_meta = pd.DataFrame(
        {
            "day": np.repeat(days, 3),
            "shift": SHIFT_ORDER * len(days),
        }
    )

    frames = []

    for machine in machines:

        cumulative = cumulative_duration_at(duration_index[machine], boundaries)

        # Exact state duration between consecutive boundaries
        durations = np.maximum(np.diff(cumulative, axis=0), 0)

        result = pd.DataFrame(durations, columns=DURATION_COLS)

        result["machine"] = machine
        result["day"] = shift_meta["day"]
        result["shift"] = shift_meta["shift"]

        frames.append(result)

    if not frames:
        raise ValueError("Select at least one machine.")

    stats = pd.concat(frames, ignore_index=True)

    # Determine calendar grouping
    if frequency == "Daily":

        stats["period"] = stats["day"]

    elif frequency == "Weekly":

        stats["period"] = stats["day"] - pd.to_timedelta(
            stats["day"].dt.weekday, unit="D"
        )

    elif frequency == "Monthly":

        stats["period"] = stats["day"].dt.to_period("M").dt.start_time

    else:
        raise ValueError(f"Unknown frequency: {frequency}")

    group_cols = ["machine", "period"]

    if by_shift:
        group_cols.append("shift")

    stats = stats.groupby(group_cols, as_index=False)[DURATION_COLS].sum()

    denominator = stats["observed_seconds"].replace(0, np.nan)

    # Calculate percentages AFTER aggregating durations
    stats["disruption_pct"] = (
        100 * stats["total_disruption_seconds"] / denominator
    ).round(2)

    stats["wait_pct"] = (100 * stats["total_wait_seconds"] / denominator).round(2)

    stats["active_pct"] = (100 * stats["total_active_seconds"] / denominator).round(2)

    stats["observed_hours"] = (stats["observed_seconds"] / 3600).round(2)

    return stats.sort_values("period").reset_index(drop=True)
