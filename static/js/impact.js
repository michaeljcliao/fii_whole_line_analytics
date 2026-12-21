let eventVersion = 0;
async function heat(d) {
  const key = $("measure").value;
  const values = d.names.map((a) =>
    d.names.map((b) => d.matrix.find((r) => r.source === a && r.target === b)),
  );
  const style =
    key === "excess_pp"
      ? { colorscale: "RdBu", reversescale: true, zmid: 0 }
      : {
          colorscale: [
            [0, "#effbfa"],
            [0.5, "#56b5b0"],
            [1, "#004358"],
          ],
          zmin: 0,
          ...(key === "conditional_pct" ? { zmax: 100 } : {}),
        };
  await Plotly.newPlot(
    "matrix",
    [
      {
        type: "heatmap",
        ...style,
        x: d.names,
        y: d.names,
        xgap: 2,
        ygap: 2,
        z: values.map((row) => row.map((r) => r?.[key] ?? null)),
        hoverongaps: false,
        text: values.map((row) =>
          row.map((r) =>
            r
              ? esc(r.source) +
                " → " +
                esc(r.target) +
                "<br>Conditional " +
                fmt(r.conditional_pct, "%") +
                " · Baseline " +
                fmt(r.baseline_pct, "%") +
                "<br>Exposure " +
                fmt(r.exposure_seconds / 60, " min") +
                " · Overlap " +
                fmt(r.overlap_seconds / 60, " min") +
                "<br>Excess " +
                fmt(r.excess_pp, " pp") +
                " · Lift " +
                fmt(r.lift, "×")
              : "",
          ),
        ),
        hovertemplate: "%{text}<extra></extra>",
        colorbar: { thickness: 12 },
      },
    ],
    {
      ...base,
      height: Math.max(435, 210 + 27 * d.names.length),
      margin: { l: 120, r: 20, t: 12, b: 135 },
      plot_bgcolor: "#e3e9ef",
      xaxis: { type: "category", tickangle: -60, fixedrange: true },
      yaxis: { type: "category", autorange: "reversed", fixedrange: true },
    },
    options,
  );
  $("matrix").on("plotly_click", ({ points: [p] }) => eventsFor(d, p.y, p.x));
}
function eventsFor(d, a, b) {
  const ids = new Set(
    d.candidates
      .filter((c) => c.source === a && c.target === b)
      .map((c) => c.event_id),
  );
  $("pair").textContent = a
    ? a + " → " + b + " · " + ids.size + " candidate events"
    : "";
  const events = d.events.filter((e) => !a || ids.has(e.event_id));
  $("event").replaceChildren(
    ...events.map(
      (e) =>
        new Option(
          e.event_id +
            " · " +
            e.machine +
            " · " +
            local(e.start_time) +
            " · " +
            fmt(e.credited_machine_minutes, " machine-min"),
          e.event_id,
        ),
    ),
  );
  $("event").onchange = () => showEvent(d);
  showEvent(d);
}
async function showEvent(d) {
  const token = ++eventVersion;
  const e = d.events.find((r) => r.event_id === $("event").value);
  Plotly.purge("detail");
  $("detail").replaceChildren();
  $("attributed").replaceChildren();
  $("competing").replaceChildren();
  if (!e) {
    $("eventInfo").textContent =
      "No qualifying events. Try all pairs or extend the window.";
    return;
  }
  $("eventInfo").textContent =
    e.machine +
    " · " +
    e.states +
    " · " +
    local(e.start_time) +
    " – " +
    local(e.end_time) +
    " · " +
    fmt(e.direct_minutes, " min") +
    " · " +
    e.affected_machines +
    " affected" +
    (e.left_clipped ? " · Onset outside window" : "");
  const waits = new Set(
    d.candidates.filter((c) => c.event_id === e.event_id).map((c) => c.wait_id),
  );
  simpleTable(
    "attributed",
    ["Target", "Wait", "Lag (s)", "Credit (s)", "Status"],
    d.selected
      .filter((c) => c.event_id === e.event_id && c.credited_seconds > 0)
      .map((c) => [
        c.target,
        c.wait_state,
        fmt(c.lag_seconds),
        fmt(c.credited_seconds),
        c.attribution,
      ]),
  );
  simpleTable(
    "competing",
    ["Wait ID", "Source", "Target", "Lag (s)", "Overlap (s)", "Result"],
    d.candidates
      .filter((c) => waits.has(c.wait_id))
      .map((c) => {
        const winner = d.selected.find((r) => r.wait_id === c.wait_id);
        return [
          c.wait_id,
          c.source,
          c.target,
          fmt(c.lag_seconds),
          fmt(c.overlap_seconds),
          !winner.credited_seconds
            ? "Unassigned"
            : winner.event_id === c.event_id
              ? "Credited"
              : "Alternative",
        ];
      }),
  );
  try {
    const detail = await api("detail", {
      machines: d.names,
      start: new Date(e.start_time - 60000).toISOString(),
      end: new Date(e.end_time + 60000).toISOString(),
    });
    if (token === eventVersion && current === d)
      await drawLanes("detail", detail, e);
  } catch (err) {
    if (token === eventVersion) $("detail").textContent = err.message;
  }
}
