import re, warnings
import pandas as pd
from config import DISPLAY_TZ

COLUMN_ALIASES = {
    "start_time": ("start_time", "start"),
    "end_time": ("end_time", "end"),
    "state": ("state",),
    "cycle_id": ("cycle_id",),
    "info": ("info",),
    "source_machine": ("machine_id", "machine"),
}


def parse_timestamp(value, timezone):
    ts = pd.Timestamp(value)
    if pd.isna(ts):
        raise ValueError("Missing timestamp")
    if ts.tzinfo is None:
        try:
            ts = ts.tz_localize(timezone, ambiguous="raise", nonexistent="raise")
        except Exception as exc:
            raise ValueError(
                f"Invalid or ambiguous local time {value} in {timezone}. Use an explicit UTC offset in CSV files."
            ) from exc
    return ts.tz_convert("UTC")


def normalize_state(value):
    if pd.isna(value) or not str(value).strip():
        return "UNKNOWN"
    return re.sub(r"[\s-]+", "_", str(value).strip().split(".")[-1].upper())


def normalize_machine(df, name, timezone, columns=None, state_aliases=None):
    columns = columns or {}
    state_aliases = state_aliases or {}
    out = pd.DataFrame(index=df.index)
    for target, candidates in COLUMN_ALIASES.items():
        source = columns.get(
            target, next((c for c in candidates if c in df.columns), None)
        )
        if source is not None and source in df.columns:
            out[target] = df[source]
        elif target in ("start_time", "end_time", "state") or target in columns:
            raise ValueError(
                f"{name}: missing column for {target}; got {list(df.columns)}"
            )
        else:
            out[target] = ""
    if out.empty:
        raise ValueError(f"{name}: CSV has no intervals")
    if out.source_machine.replace("", pd.NA).dropna().nunique() > 1:
        raise ValueError(f"{name}: expected one source machine per CSV")
    for col in ("start_time", "end_time"):
        try:
            try:
                times = pd.to_datetime(out[col], format="mixed")
                if times.dt.tz is None:
                    times = times.dt.tz_localize(timezone)
                out[col] = times.dt.tz_convert("UTC")
            except (AttributeError, ValueError):
                # Mixed offsets or a mixture of local and offset-bearing values.
                out[col] = pd.to_datetime(
                    [parse_timestamp(v, timezone) for v in out[col]], utc=True
                )
            if out[col].isna().any():
                raise ValueError("Missing timestamp")
        except Exception as exc:
            raise ValueError(f"{name}: invalid {col}: {exc}") from exc
    if (out.end_time < out.start_time).any():
        raise ValueError(f"{name}: end precedes start")
    zero = out.end_time.eq(out.start_time)
    if zero.any():
        warnings.warn(f"{name}: ignoring {zero.sum()} zero-duration intervals")
        out = out.loc[~zero].copy()
    if out.empty:
        raise ValueError(f"{name}: no positive-duration intervals")
    out["machine"] = name
    out["raw_state"] = out.state.map({s: normalize_state(s) for s in out.state.unique()}).fillna("UNKNOWN")
    out["state"] = out.raw_state.map(lambda s: state_aliases.get(s, s))
    out["duration_seconds"] = (out.end_time - out.start_time).dt.total_seconds()
    out = out.sort_values(["start_time", "end_time"]).reset_index(drop=True)
    if (out.start_time < out.end_time.cummax().shift()).any():
        raise ValueError(
            f"{name}: overlapping intervals; fix source CSV before plotting"
        )
    return out


def load_machine_csv(name, config, state_aliases=None):
    df = pd.read_csv(config["path"], dtype=str)
    return normalize_machine(
        df,
        name,
        DISPLAY_TZ,
        config.get("columns"),
        state_aliases,
    )
