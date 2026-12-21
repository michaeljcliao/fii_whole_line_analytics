const windows = {};
function extent() {
  $("start").value = stamp(meta.start);
  $("end").value = stamp(Math.ceil(meta.end / 1000) * 1000);
}
function selected() {
  return [...$("checks").querySelectorAll("input:checked")].map((c) => c.value);
}
function count() {
  $("chosen").textContent =
    "Machines (" + selected().length + "/" + meta.machines.length + ")";
}
async function refresh(preserve = false) {
  const version = ++revision;
  $("pick").open = false;
  const q = {
    machines: selected(),
    start: $("start").value,
    end: $("end").value,
    frequency: $("frequency").value,
    source: $("source").value,
    wait: $("wait").value,
  };
  $("status").textContent = "Calculating…";
  $("alerts").textContent = "";
  $(tab).hidden = true;
  try {
    if (!q.start || !q.end) throw Error("Enter both timestamps.");
    const d = await api(tab, q);
    if (version !== revision) return;
    current = d;
    $(tab).hidden = false;
    $("alerts").textContent = d.errors.join("\n");
    $("status").textContent =
      d.names.length +
      " machines　 /　 " +
      local(d.a) +
      " – " +
      local(d.b) +
      "　 /　 " +
      meta.timezone;
    if (tab === "timeline") await timeline(d);
    if (tab === "performance")
      performanceView(
        d,
        preserve !== true || [...compare].some((m) => !d.names.includes(m)),
      );
    if (tab === "impact") {
      eventsFor(d);
      await heat(d);
    }
  } catch (err) {
    if (version === revision) {
      $("alerts").textContent = err.message;
      $("status").textContent = "";
    }
  }
}
async function boot() {
  meta = await api("meta");
  clock = new Intl.DateTimeFormat("en-GB", {
    timeZone: meta.timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  });
  $("mode").textContent =
    (meta.demo ? "DEMO · Synthetic data" : "CSV · Production data") +
    "　 /　 config.json";
  $("zone").textContent = meta.timezone;
  $("checks").innerHTML = meta.machines
    .map(
      (m) =>
        '<label><input type="checkbox" checked value="' +
        esc(m) +
        '"> ' +
        esc(m) +
        "</label>",
    )
    .join("");
  $("checks").onchange = count;
  for (const key of ["all", "none"])
    $(key).onclick = () => {
      $("checks")
        .querySelectorAll("input")
        .forEach((c) => (c.checked = key === "all"));
      count();
    };
  count();
  for (const [id, states, title] of [
    ["source", meta.disruptions, "All disruptions"],
    ["wait", meta.waits, "All waits"],
  ]) {
    $(id).add(new Option(title, ""));
    states.forEach((s) => $(id).add(new Option(s, s)));
    $(id).onchange = refresh;
  }
  extent();
  windows.performance = [$("start").value, $("end").value];
  if (
    meta.demo &&
    meta.timezone === "America/Chicago" &&
    meta.start <= 1786993500000 &&
    meta.end >= 1786995000000
  ) {
    $("start").value = "2026-08-17T14:05:00";
    $("end").value = "2026-08-17T14:30:00";
  } else $("start").value = stamp(Math.max(meta.start, meta.end - 3600000));
  $("extent").onclick = extent;
  $("filters").onsubmit = (e) => {
    e.preventDefault();
    refresh();
  };
  document.querySelectorAll("nav button").forEach(
    (btn) =>
      (btn.onclick = () => {
        const group = () => (tab === "performance" ? "period" : "window");
        windows[group()] = [$("start").value, $("end").value];
        $(tab).hidden = true;
        tab = btn.dataset.tab;
        document.querySelector(".on").classList.remove("on");
        btn.classList.add("on");
        [$("start").value, $("end").value] =
          windows[group()] || windows.performance;
        refresh();
      }),
  );
  $("shift").onchange = () => performanceView(current);
  $("frequency").onchange = () => refresh(true);
  $("metric").onchange = $("split").onchange = trend;
  $("measure").onchange = () => heat(current);
  $("clear").onclick = () => eventsFor(current);
  await refresh();
}
boot().catch((err) => {
  $("alerts").textContent = err.message;
  $("mode").textContent = "Unable to load data";
});
