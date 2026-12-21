let sortKey = "wait",
  direction = -1,
  compare = new Set(),
  periods = [];
const metrics = ["wait", "disruption", "active"];
function aggregate(rows) {
  const observed = rows.reduce((n, r) => n + r.observed_seconds, 0);
  const value = { hours: observed / 3600 };
  for (const k of metrics)
    value[k] = observed
      ? (100 * rows.reduce((n, r) => n + r["total_" + k + "_seconds"], 0)) /
        observed
      : null;
  return value;
}
function performanceView(d, init = false) {
  const shift = $("shift").value;
  periods = d.periods.filter((r) => !shift || r.shift.startsWith(shift));
  const sorted = d.names
    .map((name) => ({
      name,
      ...aggregate(periods.filter((r) => r.machine === name)),
    }))
    .sort((a, b) => {
      const x = a[sortKey],
        y = b[sortKey];
      return x == null
        ? Number(y != null)
        : y == null
          ? -1
          : direction * (typeof x === "string" ? x.localeCompare(y) : x - y);
    });
  if (init) compare = new Set(sorted.slice(0, 3).map((r) => r.name));
  const cols = {
    name: "Machine",
    wait: "Wait %",
    disruption: "Disruption %",
    active: "Active %",
    hours: "Observed hours",
  };
  $("ranking").innerHTML =
    "<table><thead><tr>" +
    Object.entries(cols)
      .map(
        ([k, v]) =>
          '<th><button data-sort="' +
          k +
          '">' +
          v +
          (sortKey === k ? (direction === 1 ? " ↑" : " ↓") : "") +
          "</button></th>",
      )
      .join("") +
    "</tr></thead><tbody>" +
    sorted
      .map(
        (r, i) =>
          '<tr><td><label><input type="checkbox" data-row="' +
          i +
          '" ' +
          (compare.has(r.name) ? "checked" : "") +
          "> " +
          esc(r.name) +
          "</label></td>" +
          metrics
            .map(
              (k, j) =>
                '<td style="background:linear-gradient(to right,' +
                ["#fff0cf", "#ffe0e0", "#d9f7ec"][j] +
                " " +
                (r[k] || 0) +
                '%,transparent 0)">' +
                fmt(r[k], "%") +
                "</td>",
            )
            .join("") +
          "<td>" +
          fmt(r.hours) +
          "</td></tr>",
      )
      .join("") +
    "</tbody></table>";
  $("ranking")
    .querySelectorAll("button")
    .forEach(
      (b) =>
        (b.onclick = () => {
          direction = sortKey === b.dataset.sort ? -direction : -1;
          sortKey = b.dataset.sort;
          performanceView(d);
        }),
    );
  $("ranking")
    .querySelectorAll("input")
    .forEach(
      (c) =>
        (c.onchange = () => {
          const name = sorted[c.dataset.row].name;
          if (c.checked) compare.add(name);
          else compare.delete(name);
          trend();
        }),
    );
  trend();
}
function trend() {
  const metric = $("metric").value,
    traces = [];
  const shifts = $("split").checked
    ? [...new Set(periods.map((r) => r.shift))]
    : [""];
  for (const name of compare)
    for (const shift of shifts) {
      const groups = new Map();
      for (const r of periods) {
        if (r.machine !== name || (shift && r.shift !== shift)) continue;
        if (!groups.has(r.period)) groups.set(r.period, []);
        groups.get(r.period).push(r);
      }
      traces.push({
        name: esc(name) + (shift ? " · " + shift.split(" (")[0] : ""),
        x: [...groups.keys()],
        y: Array.from(groups.values(), (g) => aggregate(g)[metric]),
        mode: "lines+markers",
        hovertemplate: "%{x} · %{y:.2f}%<extra>%{fullData.name}</extra>",
      });
    }
  Plotly.newPlot(
    "lines",
    traces,
    {
      ...base,
      height: 420,
      margin: { l: 65, t: 20, b: 95, r: 30 },
      xaxis: { type: "category" },
      yaxis: { ticksuffix: "%", rangemode: "tozero" },
      annotations: traces.some((t) => t.y.some((y) => y != null))
        ? []
        : [
            {
              text: "Select machines with observed time to compare",
              showarrow: false,
              xref: "paper",
              yref: "paper",
              x: 0.5,
              y: 0.5,
            },
          ],
    },
    options,
  );
}
