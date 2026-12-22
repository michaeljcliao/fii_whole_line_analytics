function drawLanes(id, d, event) {
  const groups = new Map();
  for (const r of d.intervals) {
    if (!groups.has(r.state)) groups.set(r.state, []);
    groups.get(r.state).push(r);
  }
  const traces = Array.from(groups, ([state, rows]) => ({
    type: "bar",
    orientation: "h",
    name: esc(state),
    marker: { color: meta.colors[state] || "#64748b" },
    base: rows.map((r) => r.start_time),
    x: rows.map((r) => r.end_time - r.start_time),
    y: rows.map((r) => r.machine),
    text: rows.map(
      (r) => d.bucket_seconds
        ? esc(r.machine) + " · Dominant " + esc(r.state) + "<br>" +
          local(r.start_time) + " → " + local(r.end_time)
        : esc(r.machine) +
        " · " +
        esc(r.raw_state) +
        "<br>" +
        local(r.original_start) +
        " → " +
        local(r.original_end) +
        "<br>Full " +
        fmt((r.original_end - r.original_start) / 1000, " s") +
        " · Visible " +
        fmt((r.end_time - r.start_time) / 1000, " s") +
        (r.cycle_id ? "<br>Cycle " + esc(r.cycle_id) : "") +
        (id !== "detail" && r.info
          ? "<br>" + esc(r.info.length > 120
              ? r.info.slice(0, 120) + "…"
              : r.info)
          : ""),
    ),
    textposition: "none",
    hovertemplate: "%{text}<extra></extra>",
  }));
  return Plotly.newPlot(
    id,
    traces,
    {
      ...base,
      barmode: "overlay",
      bargap: 0.25,
      height: Math.max(300, 155 + d.names.length * 27),
      xaxis: { type: "linear", range: [d.a, d.b], ...ticks(d.a, d.b) },
      yaxis: {
        type: "category",
        categoryorder: "array",
        categoryarray: d.names,
        range: [d.names.length - 0.5, -0.5],
        fixedrange: true,
        tickmode: "array",
        tickvals: d.names,
        ticktext: d.names.map(esc),
      },
      shapes: event
        ? [event.start_time, event.end_time].map((x) => ({
            type: "line",
            x0: x,
            x1: x,
            yref: "paper",
            y0: 0,
            y1: 1,
            line: { dash: "dot", color: "#ac2121" },
          }))
        : [],
    },
    options,
  );
}
async function timeline(d, root = d) {
  const version = revision;
  const s = root.summary;
  $("resolution").textContent = d.bucket_seconds
    ? "Dominant state and average machine counts per " + d.bucket_seconds +
      " seconds. Blank means gaps dominated. Zoom to 2 hours or less for exact intervals."
    : "Exact intervals. Blank areas have no record.";
  $("summary").textContent =
    "Full filter window · Running " +
    fmt(s.running_pct, "%") +
    "　 •　 Active " +
    fmt(s.active_pct, "%") +
    "　 •　 Fully observed " +
    fmt(s.fully_observed_pct, "%") +
    "　 •　 Majority blocked " +
    fmt(s.widespread_blocked_minutes, " min");
  const cats = [
    "running",
    "other_active",
    "blocked",
    "starved",
    "disrupted",
    "other_known",
    "unknown",
  ];
  const colors = [
    "#20C477",
    "#56BFF1",
    "#F5AD32",
    "#F5D04C",
    "#FF4545",
    "#CBD5E1",
    "#64748B",
  ];
  const rows = [...d.counts, { ...d.counts.at(-1), start_time: d.b }];
  const x = rows.map((r) => r.start_time),
    text = x.map(local);
  const traces = cats.map((key, i) => ({
    type: "scatter",
    mode: "lines",
    name: key.replace("_", " "),
    stackgroup: "machines",
    line: { shape: "hv", width: 1, color: colors[i] },
    fillcolor: colors[i],
    x,
    text,
    y: rows.map((r) => r[key]),
    hovertemplate:
      "%{text} · " + key.replace("_", " ") + ": %{y}<extra></extra>",
  }));
  await Promise.all([
    drawLanes("lanes", d),
    Plotly.newPlot(
      "counts",
      traces,
      {
        ...base,
        height: 325,
        xaxis: { range: [d.a, d.b], ...ticks(d.a, d.b) },
        yaxis: {
          range: [0, d.names.length],
          fixedrange: true,
          title: { text: "Machines" },
        },
      },
      options,
    ),
  ]);
  let syncing = false;
  let sequence = 0;
  let timer;
  function reset() {
    clearTimeout(timer);
    sequence++;
    if (d === root) zoom(root.a, root.b, false);
    else timeline(root);
  }
  async function zoom(a, b, reload = true) {
    if (syncing) return;
    clearTimeout(timer);
    const token = ++sequence;
    if (reload && d.bucket_seconds && b - a >= 1) {
      timer = setTimeout(async () => {
        if (version !== revision || token !== sequence) return;
        try {
          const detail = await api("timeline", {
            machines: root.names,
            start: new Date(Math.max(root.a, Math.floor(a))).toISOString(),
            end: new Date(Math.min(root.b, Math.ceil(b))).toISOString(),
          });
          if (version === revision && token === sequence)
            await timeline(detail, root);
        } catch (err) {
          if (version === revision && token === sequence)
            $("resolution").textContent = "Zoom detail unavailable. " + err.message;
        }
      }, 180);
    }
    syncing = true;
    const { tickvals, ticktext } = ticks(a, b);
    try {
      await Promise.all(
        ["lanes", "counts"].map((id) =>
          Plotly.relayout(id, {
            "xaxis.range": [a, b],
            "xaxis.tickvals": tickvals,
            "xaxis.ticktext": ticktext,
          }),
        ),
      );
    } finally {
      syncing = false;
    }
  }
  $("reset").onclick = reset;
  for (const id of ["lanes", "counts"])
    $(id).on("plotly_relayout", (e) => {
      if (syncing) return;
      if (e["xaxis.autorange"]) reset();
      else if ("xaxis.range[0]" in e)
        zoom(e["xaxis.range[0]"], e["xaxis.range[1]"]);
    });
}
