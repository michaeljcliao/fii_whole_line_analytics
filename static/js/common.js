const $ = (id) => document.getElementById(id);
const fmt = (x, unit = "") =>
  x == null || !Number.isFinite(x) ? "—" : x.toFixed(2) + unit;
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const options = { responsive: true, displaylogo: false, scrollZoom: false };
const base = {
  font: { family: "Arial", size: 12, color: "#344e68" },
  margin: { l: 135, r: 25, t: 15, b: 65 },
  legend: { orientation: "h", y: -0.14 },
  hoverlabel: { align: "left" },
  dragmode: "zoom",
};
let meta,
  clock,
  current,
  tab = "timeline",
  revision = 0;
function stamp(ms) {
  const fields = Object.fromEntries(
    clock.formatToParts(new Date(ms)).map((p) => [p.type, p.value]),
  );
  return (
    fields.year +
    "-" +
    fields.month +
    "-" +
    fields.day +
    "T" +
    fields.hour +
    ":" +
    fields.minute +
    ":" +
    fields.second
  );
}
const local = (ms) => stamp(ms).replace("T", " ");
async function api(mode, body) {
  const r = await fetch(
    "/api/" + mode,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!r.headers.get("content-type")?.includes("json"))
    throw Error("Server error. Check the Python console.");
  const d = await r.json();
  if (!r.ok) throw Error(d.error);
  return d;
}
function simpleTable(id, labels, rows) {
  $(id).innerHTML = rows.length
    ? "<table><thead><tr>" +
      labels.map((x) => "<th>" + esc(x) + "</th>").join("") +
      "</tr></thead><tbody>" +
      rows
        .map(
          (row) =>
            "<tr>" +
            row.map((x) => "<td>" + esc(x) + "</td>").join("") +
            "</tr>",
        )
        .join("") +
      "</tbody></table>"
    : "No matching waits.";
}
function ticks(a, b) {
  const tickvals = Array.from({ length: 6 }, (_, i) => a + ((b - a) * i) / 5);
  return {
    tickvals,
    ticktext: tickvals.map((t) =>
      local(t).slice(b - a >= 86400000 ? 5 : 11, b - a >= 86400000 ? 16 : 19),
    ),
  };
}
