"use strict";
const LEVEL_COLOR = {1: "#4ade80", 2: "#f5c069", 3: "#fb923c", 4: "#ef4444"};
const LEVEL_NAME = {1: "verde", 2: "amarelo", 3: "laranja", 4: "vermelho"};
const TREND = {subindo: ["↑", "t-up", "subindo"], caindo: ["↓", "t-down", "caindo"], estavel: ["→", "t-flat", "estável"]};
const NF = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0});
const NF1 = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 1});
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = (v, f = NF) => (v == null ? "–" : f.format(v));
const dateBR = (iso) => iso.split("-").reverse().join("/");

const state = {data: null, geo: null, disease: "dengue", selected: null};

async function load() {
  const [data, geo] = await Promise.all([
    fetch("data/dengue.json").then((r) => r.json()),
    fetch("data/municipios.geojson").then((r) => r.json()),
  ]);
  state.data = data;
  state.geo = geo;
  const upd = dateBR(data.data_fetched_at.slice(0, 10));
  $("stamp").textContent =
    `semana de ${dateBR(data.latest_week_start)} (SE ${String(data.latest_se).slice(4)}/${String(data.latest_se).slice(0, 4)}) · dados baixados em ${upd}`;
  buildMap();
  renderModel();
  render();
}

const cityData = (c) => c[state.disease];
const rows = () => state.data.cities.filter((c) => cityData(c));

function render() {
  renderKpis();
  paintMap();
  renderList();
  if (state.selected) renderDetail(state.selected);
}

function renderKpis() {
  const r = rows();
  const total = r.reduce((s, c) => s + (cityData(c).cases || 0), 0);
  const pop = r.reduce((s, c) => s + (c.pop || 0), 0);
  const alert = r.filter((c) => (cityData(c).level || 0) >= 2).length;
  const up = r.filter((c) => cityData(c).trend === "subindo").length;
  const top = [...r].sort((a, b) => (cityData(b).incidence || 0) - (cityData(a).incidence || 0))[0];
  const k = (v, l) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`;
  $("kpis").innerHTML =
    k(fmt(total), "casos estimados na semana (estado)") +
    k(fmt(total / pop * 1e5, NF1), "incidência no estado, por 100 mil") +
    k(`${alert} de ${r.length}`, "municípios em alerta amarelo ou pior") +
    k(String(up), "municípios com tendência de alta") +
    (top ? k(esc(top.name), `maior incidência: ${fmt(cityData(top).incidence, NF1)} por 100 mil`) : "");
  $("legend").innerHTML = [1, 2, 3, 4].map((l) => `<span><i style="background:${LEVEL_COLOR[l]}"></i>${LEVEL_NAME[l]}</span>`).join("") +
    `<span><i style="background:var(--l0)"></i>sem dado</span>`;
}

// ---- mapa (projeção equiretangular com correção de latitude) ----
function buildMap() {
  const pts = [];
  const walk = (c) => (typeof c[0] === "number" ? pts.push(c) : c.forEach(walk));
  state.geo.features.forEach((f) => walk(f.geometry.coordinates));
  const lon = pts.map((p) => p[0]), lat = pts.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...lon), Math.max(...lon), Math.min(...lat), Math.max(...lat)];
  const k = Math.cos(((y0 + y1) / 2) * Math.PI / 180);
  const P = (p) => `${((p[0] - x0) * k).toFixed(3)},${(y1 - p[1]).toFixed(3)}`;
  const ring = (r) => "M" + r.map(P).join("L") + "Z";
  const path = (g) => (g.type === "Polygon" ? g.coordinates : g.coordinates.flat()).map(ring).join("");
  const svg = $("map");
  svg.setAttribute("viewBox", `-0.1 -0.1 ${((x1 - x0) * k + 0.2).toFixed(3)} ${(y1 - y0 + 0.2).toFixed(3)}`);
  svg.innerHTML = state.geo.features
    .map((f) => `<path data-g="${f.properties.geocode}" d="${path(f.geometry)}"></path>`)
    .join("");
  const tip = $("tip");
  svg.addEventListener("pointermove", (e) => {
    const p = e.target.closest("path");
    if (!p) return (tip.hidden = true);
    const c = state.data.cities.find((x) => x.geocode == p.dataset.g);
    const d = c && cityData(c);
    tip.innerHTML = `<b>${esc(c.name)}</b><br>${d ? `${fmt(d.cases)} casos · ${fmt(d.incidence, NF1)}/100 mil<br>nível ${d.level_name || "–"}` : "sem dado"}`;
    const box = svg.parentElement.getBoundingClientRect();
    tip.style.left = Math.min(e.clientX - box.left + 12, box.width - 150) + "px";
    tip.style.top = e.clientY - box.top + 12 + "px";
    tip.hidden = false;
  });
  svg.addEventListener("pointerleave", () => (tip.hidden = true));
  svg.addEventListener("click", (e) => {
    const p = e.target.closest("path");
    if (p) select(Number(p.dataset.g), true);
  });
}

function paintMap() {
  document.querySelectorAll("#map path").forEach((p) => {
    const c = state.data.cities.find((x) => x.geocode == p.dataset.g);
    const d = c && cityData(c);
    p.style.fill = d && d.level ? LEVEL_COLOR[d.level] : "var(--l0)";
    p.classList.toggle("sel", Number(p.dataset.g) === state.selected);
  });
}

// ---- lista ----
function renderList() {
  const q = $("q").value.trim().toLowerCase();
  const sort = $("sort").value;
  const key = {inc: (c) => -(cityData(c).incidence || 0), cases: (c) => -(cityData(c).cases || 0), level: (c) => -(cityData(c).level || 0)};
  let r = rows().filter((c) => c.name.toLowerCase().includes(q));
  r.sort(sort === "name" ? (a, b) => a.name.localeCompare(b.name, "pt-BR") : (a, b) => key[sort](a) - key[sort](b) || a.name.localeCompare(b.name, "pt-BR"));
  $("cities").innerHTML = r.map((c) => {
    const d = cityData(c);
    const t = TREND[d.trend] || ["", "t-flat", "sem tendência"];
    const color = d.level ? LEVEL_COLOR[d.level] : "var(--l0)";
    return `<li data-g="${c.geocode}" class="${c.geocode === state.selected ? "sel" : ""}" tabindex="0">
      <span class="nm"><i class="dot" style="background:${color}" title="nível ${d.level_name || "–"}"></i>${esc(c.name)}${d.stale ? ' <span class="stale" title="dados desatualizados">●</span>' : ""}</span>
      ${spark(d.series_inc.slice(-26), color)}
      <span class="meta">${fmt(d.cases)} ${d.cases === 1 ? "caso" : "casos"} · ${fmt(d.incidence, NF1)}/100 mil · <span class="${t[1]}">${t[0]} ${t[2]}</span></span></li>`;
  }).join("") || "<li>Nenhum município encontrado.</li>";
}

function spark(vals, color) {
  const v = vals.map((x) => x ?? 0), max = Math.max(...v, 1);
  const pts = v.map((y, i) => `${(i / (v.length - 1) * 84).toFixed(1)},${(28 - (y / max) * 26).toFixed(1)}`).join(" ");
  return `<svg viewBox="0 0 84 30" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.5"/></svg>`;
}

$("cities").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-g]");
  if (li) select(Number(li.dataset.g), false);
});
$("cities").addEventListener("keydown", (e) => {
  const li = e.target.closest("li[data-g]");
  if (li && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); select(Number(li.dataset.g), false); }
});
$("q").addEventListener("input", renderList);
$("sort").addEventListener("change", renderList);
$("disease").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-d]");
  if (!b) return;
  state.disease = b.dataset.d;
  document.querySelectorAll("#disease button").forEach((x) => x.setAttribute("aria-selected", x === b));
  render();
});

function select(g, scroll) {
  state.selected = g;
  paintMap();
  renderList();
  renderDetail(g);
  if (scroll) $("detail").scrollIntoView({behavior: "smooth", block: "start"});
}

// ---- detalhe: série de 52 semanas + previsão ----
function renderDetail(g) {
  const c = state.data.cities.find((x) => x.geocode === g);
  const d = c && cityData(c);
  $("detail").hidden = !d;
  if (!d) return;
  const t = TREND[d.trend] || ["", "t-flat", "sem tendência"];
  $("dname").innerHTML = `${esc(c.name)} <small style="color:var(--mut);font:400 .8rem 'JetBrains Mono',monospace">${fmt(c.pop)} hab. · nível ${d.level_name || "–"} · Rt ${fmt(d.rt, NF1)} · notificados até agora: ${fmt(d.cases_notified)} · <span class="${t[1]}">${t[0]} ${t[2]}</span></small>`;
  const fc = state.disease === "dengue" ? d.forecast || [] : [];
  $("chart").innerHTML = chart(d, fc);
  $("dtable").innerHTML = fc.length
    ? `<table><tr><th>Previsão</th><th>semana de</th><th>casos/100 mil</th><th>faixa 10–90%</th><th>casos</th></tr>` +
      fc.map((f) => `<tr><td>+${f.h} sem.</td><td>${dateBR(addWeeks(d.week_start, f.h))}</td><td>${fmt(f.inc, NF1)}</td><td>${fmt(f.low, NF1)} a ${fmt(f.high, NF1)}</td><td>${fmt(f.cases)}</td></tr>`).join("") + "</table>"
    : state.disease === "dengue" ? "" : '<p class="hint">A previsão cobre só a dengue.</p>';
}

function addWeeks(iso, n) {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + 7 * n);
  return d.toISOString().slice(0, 10);
}

function chart(d, fc) {
  const W = 640, H = 250, L = 38, R = 8, T = 12, B = 26;
  const hist = d.series_inc.map((v) => v ?? 0), n = hist.length, total = n + (fc.length ? 4 : 0);
  const maxHist = Math.max(...hist, 1);
  const maxFc = fc.length ? Math.max(...fc.map((f) => f.inc)) * 1.6 : 0;
  const ymax = Math.max(maxHist * 1.1, maxFc, 5);
  const X = (i) => L + (i / (total - 1)) * (W - L - R);
  const Y = (v) => T + (1 - Math.min(v, ymax) / ymax) * (H - T - B);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Incidência semanal nas últimas 52 semanas e previsão">`;
  for (let i = 0; i <= 4; i++) {
    const v = (ymax * i) / 4;
    s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#1c2740"/><text x="${L - 4}" y="${Y(v) + 3}" text-anchor="end">${fmt(v)}</text>`;
  }
  const dates = d.series_dates;
  [0, Math.floor(n / 2), n - 1].forEach((i) => (s += `<text x="${X(i)}" y="${H - 8}" text-anchor="middle">${dateBR(dates[i]).slice(0, 5)}</text>`));
  s += `<polyline fill="none" stroke="#2dd4bf" stroke-width="2" points="${hist.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}"/>`;
  if (fc.length) {
    const up = fc.map((f, k) => `${X(n + k).toFixed(1)},${Y(f.high).toFixed(1)}`);
    const lo = fc.map((f, k) => `${X(n + k).toFixed(1)},${Y(f.low).toFixed(1)}`).reverse();
    const start = `${X(n - 1).toFixed(1)},${Y(hist[n - 1]).toFixed(1)}`;
    s += `<polygon fill="#a78bfa" fill-opacity=".18" points="${[start, ...up, ...lo].join(" ")}"/>`;
    s += `<polyline fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="5 4" points="${[start, ...fc.map((f, k) => `${X(n + k).toFixed(1)},${Y(f.inc).toFixed(1)}`)].join(" ")}"/>`;
    s += `<text x="${X(n + 1.5)}" y="${T + 10}" text-anchor="middle" style="fill:#a78bfa">previsão</text>`;
  }
  return s + `<text x="${L}" y="${T}" style="fill:#2dd4bf">casos por 100 mil por semana</text></svg>`;
}

// ---- avaliação do modelo ----
function renderModel() {
  const hs = state.data.model.horizons;
  const H = Object.keys(hs).filter((h) => hs[h].pooled);
  const yrs = state.data.model.test_years.join(", ");
  const best = (o) => ["model", "persistence", "seasonal"].reduce((a, b) => (o[a].mae_inc <= o[b].mae_inc ? a : b));
  const wins = H.filter((h) => best(hs[h].pooled) === "model");
  const losses = H.filter((h) => best(hs[h].pooled) !== "model");
  const nm = {model: "o modelo", persistence: "a persistência", seasonal: "a sazonal ingênua"};
  $("modeltext").innerHTML =
    `Teste em temporadas que o modelo não viu (${yrs}): ele é treinado só com semanas anteriores a cada ano e depois prevê o ano inteiro. ` +
    `As referências são a <b>persistência</b> (a próxima semana repete a última) e a <b>sazonal ingênua</b> (repete a mesma semana do ano anterior). ` +
    `Erro absoluto médio por município e semana; menor é melhor. ` +
    (wins.length ? `O modelo é o melhor em ${wins.map((h) => `+${h}`).join(", ")} sem. ` : "O modelo não vence as referências em nenhum horizonte. ") +
    (losses.length ? `Em ${losses.map((h) => `+${h} sem. (${nm[best(hs[h].pooled)]})`).join(", ")} ele perde. ` : "") +
    `Os valores de teste usam as séries já revisadas pelo InfoDengue, então em tempo real o erro tende a ser maior.`;
  const head = "<tr><th>Horizonte</th><th>Modelo</th><th>Persistência</th><th>Sazonal ingênua</th></tr>";
  const cell = (o, k, m) => `<td class="${best(o) === k ? "best" : ""}">${fmt(o[k][m], NF1)}</td>`;
  const body = (m) => H.map((h) => {
    const p = hs[h].pooled;
    return `<tr><td>+${h} sem.</td>${["model", "persistence", "seasonal"].map((k) => cell(p, k, m)).join("")}</tr>`;
  }).join("");
  $("mtable").innerHTML = `<caption style="text-align:left;color:var(--mut)">MAE em casos por 100 mil por semana</caption>${head}${body("mae_inc")}` +
    `<tr><th colspan="4" style="text-align:left;padding-top:14px">MAE em casos por semana, por município</th></tr>${body("mae_cases")}`;
  const years = state.data.model.test_years;
  $("stable").innerHTML = `<tr><th>Horizonte / ano</th><th>Modelo</th><th>Persistência</th><th>Sazonal ingênua</th></tr>` +
    H.flatMap((h) => years.filter((y) => hs[h].seasons[y]).map((y) => {
      const s = hs[h].seasons[y];
      return `<tr><td>+${h} sem. · ${y}</td>${["model", "persistence", "seasonal"].map((k) => cell(s, k, "mae_inc")).join("")}</tr>`;
    })).join("");
}

load().catch((e) => { $("stamp").textContent = "não foi possível carregar os dados"; console.error(e); });
