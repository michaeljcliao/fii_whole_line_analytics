from flask import Flask, render_template, request, jsonify, Response
from plotly.offline import get_plotlyjs
import json
import pandas as pd
from config import (
    CFG,
    DISPLAY_TZ,
    STAGES,
    WAIT_STATES,
    DISRUPTION_STATES,
    RUNNING_STATES,
    ACTIVE_STATES,
)
from repository import read_line
from intervals import analysis_window, extract_episodes
from trends import build_duration_index, calculate_period_stats
from concurrency import calculate_concurrent_utilization, summarize_concurrent
from roots import (
    trace_disruption_propagation,
    select_root_candidates,
    summarize_root_events,
)
from impact import calculate_impact_matrix

app = Flask(__name__)


def rows(df):
    return json.loads(df.to_json(orient="records", date_unit="ms"))


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/plotly.js")
def plotly():
    return Response(
        get_plotlyjs(),
        mimetype="application/javascript",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)), 400


@app.get("/api/meta")
def metadata():
    df, errors = read_line()
    start, end = df.start_time.min(), df.end_time.max()
    return jsonify(
        machines=list(df.machine.unique()),
        errors=errors,
        timezone=DISPLAY_TZ,
        demo=CFG["demo"],
        colors=CFG["colors"],
        start=start.timestamp() * 1000,
        end=end.timestamp() * 1000,
        disruptions=sorted(DISRUPTION_STATES),
        waits=sorted(WAIT_STATES),
    )


def subset(value, states):
    if not value:
        return states
    if value not in states:
        raise ValueError("Unknown state")
    return {value}


@app.post("/api/<mode>")
def analyze(mode):
    q = request.get_json()
    df, errors = read_line()
    names = [m for m in df.machine.unique() if m in q.get("machines", [])]
    if not names:
        raise ValueError("Select at least one available machine.")
    view, a, b = analysis_window(
        df[df.machine.isin(names)], q.get("start"), q.get("end")
    )
    if view.empty:
        raise ValueError("No intervals in this window. Adjust dates or machines.")
    result = dict(
        names=names, errors=errors, a=a.timestamp() * 1000, b=b.timestamp() * 1000
    )
    if mode == "performance":
        idx = build_duration_index(view)
        periods = calculate_period_stats(
            idx,
            list(idx),
            a.tz_convert(DISPLAY_TZ).date(),
            (b - pd.Timedelta(nanoseconds=1)).tz_convert(DISPLAY_TZ).date(),
            q["frequency"],
            True,
        )
        periods["period"] = periods.period.dt.strftime("%Y-%m-%d")
        result.update(periods=rows(periods))
    elif mode == "impact":
        ds = subset(q.get("source"), DISRUPTION_STATES)
        ws = subset(q.get("wait"), WAIT_STATES)
        matrix = calculate_impact_matrix(view, names, ds, ws)
        d = extract_episodes(view, ds, CFG["min_disruption_seconds"], "D")
        w = extract_episodes(view, ws, CFG["min_wait_seconds"], "W", True)
        candidates = trace_disruption_propagation(d, w, STAGES, CFG["max_lag_seconds"])
        selected, _ = select_root_candidates(candidates, w)
        result.update(
            matrix=rows(matrix),
            events=rows(summarize_root_events(d, selected)),
            candidates=rows(candidates),
            selected=rows(selected),
        )
    elif mode in ("timeline", "detail"):
        result["intervals"] = rows(
            view[
                [
                    "machine",
                    "start_time",
                    "end_time",
                    "state",
                    "raw_state",
                    "original_start",
                    "original_end",
                    "cycle_id",
                    "info",
                ]
            ]
        )
        if mode == "timeline":
            counts = calculate_concurrent_utilization(
                view, names, a, b, RUNNING_STATES, ACTIVE_STATES, DISRUPTION_STATES
            )
            result.update(
                counts=rows(counts),
                summary=rows(summarize_concurrent(counts, len(names)))[0],
            )
    else:
        raise ValueError("Unknown view")
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
