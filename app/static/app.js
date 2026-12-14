const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";

function banner(msg, kind) {
  const b = $("banner");
  b.textContent = msg;           // textContent: never interpret user/server text as HTML
  b.className = kind;
  b.hidden = !msg;
}

function patientId() {
  return $("patient").value.trim();
}

async function api(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (e) {
    throw new Error("Network error: could not reach the server. Please check your connection and try again.");
  }
  let data = {};
  try { data = await res.json(); } catch (e) { /* non-JSON error body */ }
  if (!res.ok) {
    const details = data.details ? " " + Object.values(data.details).join("; ") : "";
    throw new Error((data.error || `Server error (${res.status})`) + details);
  }
  return data;
}

function renderTable(logs) {
  const tbody = $("rows");
  tbody.replaceChildren();
  for (const l of logs) {         // already ascending: latest at the bottom
    const tr = document.createElement("tr");
    for (const text of [new Date(l.timestamp).toLocaleString(), l.description, String(l.severity)]) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
  $("empty").hidden = logs.length > 0;
}

function el(name, attrs, text) {
  const n = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}

function renderChart(points) {
  const box = $("chart");
  box.replaceChildren();
  if (!points.length) {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "No data in the last 30 days.";
    box.appendChild(p);
    return;
  }
  const W = 700, H = 240, L = 36, R = 12, T = 12, B = 28;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
  const day = 86400000;
  const end = new Date(); end.setUTCHours(0, 0, 0, 0);
  const start = end.getTime() - 29 * day;
  const x = (t) => L + ((t - start) / (29 * day)) * (W - L - R);
  const y = (v) => T + (1 - (v - 1) / 9) * (H - T - B);

  for (const v of [1, 5, 10]) {
    svg.appendChild(el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "currentColor", "stroke-opacity": ".15" }));
    svg.appendChild(el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, v));
  }
  for (const i of [0, 10, 20, 29]) {
    const d = new Date(start + i * day);
    svg.appendChild(el("text", { x: x(start + i * day), y: H - 8, "text-anchor": "middle" }, d.toISOString().slice(5, 10)));
  }
  const pts = points.map((p) => [x(Date.parse(p.date + "T00:00:00Z")), y(p.average), p]);
  svg.appendChild(el("polyline", { points: pts.map((p) => p[0] + "," + p[1]).join(" "), fill: "none", stroke: "#0b7a75", "stroke-width": 2.5 }));
  for (const [cx, cy, p] of pts) {
    const c = el("circle", { cx, cy, r: 4, fill: "#0b7a75" });
    c.appendChild(el("title", {}, `${p.date}: avg ${p.average} (${p.count} entries)`));
    svg.appendChild(c);
  }
  box.appendChild(svg);
}

async function refresh() {
  const id = patientId();
  if (!id) { banner("Enter a patient ID first.", "error"); return; }
  try {
    const [logs, trend] = await Promise.all([
      api(`/api/patients/${encodeURIComponent(id)}/symptoms`),
      api(`/api/patients/${encodeURIComponent(id)}/trends`),
    ]);
    renderTable(logs.logs);
    renderChart(trend.points);
    banner("", "");
  } catch (e) {
    banner(e.message, "error");
  }
}

$("form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const description = $("desc").value.trim();
  if (!description) { banner("Please describe your symptom.", "error"); return; }
  const btn = $("submit");
  btn.disabled = true;
  try {
    await api("/api/symptoms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ patient_id: patientId(), description, severity: Number($("sev").value) }),
    });
    $("desc").value = "";
    await refresh();
    banner("Symptom logged.", "ok");
  } catch (e) {
    banner("Could not save your entry. " + e.message, "error");
  } finally {
    btn.disabled = false;
  }
});

$("sev").addEventListener("input", () => { $("sevOut").textContent = $("sev").value; });
$("load").addEventListener("click", refresh);
refresh();
