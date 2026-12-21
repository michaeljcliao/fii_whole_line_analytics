import pandas as pd
import numpy as np
from intervals import ranges_for, seconds, intersect_ranges


def calculate_impact_matrix(view, machine_order, disruption_states, wait_states):
    parts = {m: view[view.machine.eq(m)] for m in machine_order}
    observed = {m: ranges_for(g[~g.state.isin({"UNKNOWN"})]) for m, g in parts.items()}
    waits = {m: ranges_for(g, wait_states) for m, g in parts.items()}
    disruptions = {m: ranges_for(g, disruption_states) for m, g in parts.items()}
    rows = []
    for a in machine_order:
        for b in machine_order:
            if a == b:
                continue
            common = intersect_ranges(observed[a], observed[b])
            exposure = intersect_ranges(disruptions[a], observed[b])
            overlap = seconds(intersect_ranges(exposure, waits[b]))
            exp = seconds(exposure)
            base_exp = max(0, seconds(common) - exp)
            base_wait = max(0, seconds(intersect_ranges(common, waits[b])) - overlap)
            rate = overlap / exp if exp else np.nan
            base = base_wait / base_exp if base_exp else np.nan
            rows.append(
                dict(
                    source=a,
                    target=b,
                    exposure_seconds=exp,
                    overlap_seconds=overlap,
                    baseline_seconds=base_exp,
                    conditional_pct=100 * rate,
                    baseline_pct=100 * base,
                    excess_pp=100 * (rate - base),
                    lift=rate / base if base > 0 else np.nan,
                )
            )
    return pd.DataFrame(
        rows,
        columns=[
            "source",
            "target",
            "exposure_seconds",
            "overlap_seconds",
            "baseline_seconds",
            "conditional_pct",
            "baseline_pct",
            "excess_pp",
            "lift",
        ],
    )
