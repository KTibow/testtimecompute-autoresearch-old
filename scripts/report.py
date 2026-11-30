"""Build results/report.html (self-contained page) from results/summary.json and results/findings.json."""
import json, pathlib, collections, math
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text())
F = json.loads((ROOT / "results" / "findings.json").read_text()) if (ROOT / "results" / "findings.json").exists() else dict(lede="Results pending.", bullets=[], caveats=[])

def r3(x):
    return None if x is None else round(x, 4)

configs = [dict(m=c["model"], e=c["effort"], a=c["adapt"], f=c["family"], n=c["n"], rubric=r3(c["rubric"]), pct=r3(c["pct"]), judge=r3(c["judge"]),
                elo=c["elo"], cost=r3(c["cost"]), nocache=r3(c["cost_nocache"]), disc=r3(c["cost_disc"]), wtok=c["wtok"] and round(c["wtok"]),
                wall=c["wall_s"] and round(c["wall_s"]), crit=c["crit_s"] and round(c["crit_s"]), turns=c["turns"] and round(c["turns"]), agents=c["agents"] and round(c["agents"], 1))
           for c in S["configs"]]
effects = {a: dict(n=e["n"], rubric=r3(e["d_rubric"]), rubric_ci=e["d_rubric_ci"] and [r3(x) for x in e["d_rubric_ci"]], pct=r3(e["d_pct"]),
                   pct_ci=e["d_pct_ci"] and [r3(x) for x in e["d_pct_ci"]], judge=r3(e["d_judge"]), wins=e["wins"], losses=e["losses"],
                   cost_x=r3(e["cost_x"]), wtok_x=r3(e["wtok_x"]), time_x=r3(e["time_x"]), by_task={k: r3(v) for k, v in e["by_task"].items()})
           for a, e in S["effects"].items()}
tasks = sorted({c["task"] for c in S["cells"]})
swarm = collections.defaultdict(lambda: dict(n=0, posts=0, tags=collections.Counter()))
for c in S["cells"]:
    if c["adapt"].startswith("swarm"):
        s = swarm[c["adapt"]]; s["n"] += 1; s["posts"] += c.get("board_posts") or 0; s["tags"].update(c.get("board_tags") or {})
swarm = {k: dict(n=v["n"], posts=round(v["posts"] / max(1, v["n"]), 1), tags={t: round(x / max(1, v["n"]), 1) for t, x in v["tags"].most_common()}) for k, v in swarm.items()}
DATA = dict(configs=configs, effects=effects, tasks=tasks, swarm=swarm, n_cells=S["n_cells"], n_judged=S["n_judged"], findings=F, extra=S.get("extra", {}))

HTML = r"""<title>Test-Time Compute Frontier</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap">
<style>
/* layout: one reading column; charts break out to the full column width; lab-notebook restraint, numbers tabular */
:root{--bg:#fbfbf9;--surface:#ffffff;--fg:#1b1d1f;--muted:#62676d;--rule:#e2e3df;--grid:#ecede9;
 --single:#6b7178;--plan:#257de0;--sub:#f47230;--swarm:#00b894;--pos:#257de0;--neg:#f47230;
 --display:"Space Grotesk","Inter",system-ui,sans-serif;--body:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#15171a;--surface:#1c1f23;--fg:#ecedee;--muted:#9aa0a6;--rule:#2c3035;--grid:#24282d;
 --single:#a3a9b0;--plan:#338ced;--sub:#e76624;--swarm:#00a888;--pos:#338ced;--neg:#e76624;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#15171a;--surface:#1c1f23;--fg:#ecedee;--muted:#9aa0a6;--rule:#2c3035;--grid:#24282d;
 --single:#a3a9b0;--plan:#338ced;--sub:#e76624;--swarm:#00a888;--pos:#338ced;--neg:#e76624;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:15px;line-height:1.55}
.wrap{max-width:1040px;margin:0 auto;padding-block:36px 64px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:34px}
h1{font-family:var(--display);font-size:clamp(26px,4vw,38px);line-height:1.1;margin:0;text-wrap:balance;font-weight:600}
h2{font-family:var(--display);font-size:20px;margin:0;font-weight:600;text-wrap:balance}
p{margin:0;max-width:68ch}.lede{font-size:17px}
.eyebrow{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
section{display:flex;flex-direction:column;gap:14px}
ul{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;max-width:72ch}
.muted{color:var(--muted)}.small{font-size:13px}
.controls{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.seg{display:inline-flex;border:1px solid var(--rule);border-radius:8px;overflow:hidden;background:var(--surface)}
.seg button{font:inherit;font-size:13px;padding:6px 12px;border:0;background:transparent;color:var(--fg);cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--fg);color:var(--bg)}
.seg button:focus-visible{outline:2px solid var(--plan);outline-offset:-2px}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--muted);align-items:center}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:11px;height:11px;border-radius:50%;display:inline-block}
.panels{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:16px}
.panel{background:var(--surface);border:1px solid var(--rule);border-radius:10px;padding:12px 12px 6px;min-width:0}
.panel h3{margin:0 0 4px;font-size:14px;font-weight:600}
svg{display:block;width:100%;height:auto;overflow:visible}
svg text{font-family:var(--body);fill:var(--muted);font-size:11px;font-variant-numeric:tabular-nums}
svg text.lab{fill:var(--fg)}
.scroll{overflow-x:auto;border:1px solid var(--rule);border-radius:10px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:7px 10px;text-align:right;border-bottom:1px solid var(--rule);white-space:nowrap}
th:first-child,td:first-child,td.l,th.l{text-align:left}
th{font-weight:600;color:var(--muted);font-size:12px;position:sticky;top:0;background:var(--surface)}
tr:last-child td{border-bottom:0}
td.heat{position:relative}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--bg);padding:8px 10px;border-radius:8px;font-size:12px;line-height:1.45;max-width:260px;z-index:20;font-variant-numeric:tabular-nums}
code{font-size:.92em;background:var(--grid);padding:1px 5px;border-radius:4px}
details summary{cursor:pointer;font-weight:600}
</style>
<div class="wrap">
<header style="display:flex;flex-direction:column;gap:12px">
 <div class="eyebrow">Benchmark report · InferHub cheap models · official list prices</div>
 <h1>Test-Time Compute Frontier</h1>
 <p class="lede" id="lede"></p>
 <p class="muted small" id="meta"></p>
</header>
<section><h2>What we found</h2><ul id="bullets"></ul></section>
<section>
 <h2>Cost against performance, one dot per model × effort × strategy</h2>
 <p class="muted small">Horizontal axis: mean cost per task at official list prices (log scale, ideal prefix caching at 10% of input price). Each dot averages one run on each of eight tasks. The thin line is the cost-performance frontier within the panel.</p>
 <div class="controls"><div class="seg" id="metric" role="group" aria-label="Vertical axis"></div></div>
 <div class="legend" id="legend"></div>
 <div class="panels" id="panels"></div>
</section>
<section>
 <h2>What each strategy adds over a single agent</h2>
 <p class="muted small">Paired differences against the single agent with the same model, effort and task (DeepSeek V4.1 Flash and GLM-5.3, low and high effort). Dot = mean, line = 95% interval. Cost and time are geometric-mean ratios to the single agent.</p>
 <div class="panel"><svg id="fx" role="img" aria-label="Paired effect of each strategy versus a single agent"></svg></div>
</section>
<section>
 <h2>Where it helps: change in outcome percentile by task</h2>
 <div class="scroll"><table id="heat"></table></div>
</section>
<div id="tables" style="display:flex;flex-direction:column;gap:34px"></div>
<section><h2>How the swarms talked</h2><div class="scroll"><table id="swarm"></table></div></section>
<section><h2>Caveats</h2><ul id="caveats"></ul></section>
<section><details><summary>All configurations (table view)</summary><div class="scroll" style="margin-top:12px"><table id="all"></table></div></details></section>
</div>
<div id="tip" hidden></div>
<script>
const D = __DATA__;
const FAM = {single:"Single agent / restarts", plan:"Elo idea tournament", subagents:"Subagents", swarm:"Swarm"};
const COL = {single:"var(--single)", plan:"var(--plan)", subagents:"var(--sub)", swarm:"var(--swarm)"};
const MODELS = ["deepseek-v4.1-flash","glm-5.3","claude-haiku-5.5","muse-ember-1.0","glm-5.3-flash"].filter(m => D.configs.some(c => c.m === m));
const METRICS = {rubric:["Rubric performance","0.5 × outcome percentile + 0.5 × blind judge"], pct:["Outcome percentile","hidden evaluators, rank within task"], judge:["Judge score","7 criteria, verified by execution"], elo:["Elo","pairwise on outcomes across tasks"]};
let metric = "rubric";
const $ = id => document.getElementById(id), NS = "http://www.w3.org/2000/svg";
const el = (t, a = {}, txt) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
const fmt$ = v => v == null ? "–" : v >= 1 ? "$" + v.toFixed(2) : v >= 0.01 ? "$" + v.toFixed(3) : "$" + v.toFixed(4);
const f2 = v => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(2), f1 = v => v == null ? "–" : v.toFixed(2);
const tip = $("tip");
function showTip(ev, html) { tip.innerHTML = html; tip.hidden = false; const w = tip.offsetWidth, h = tip.offsetHeight; let x = ev.clientX + 14, y = ev.clientY + 14; if (x + w > innerWidth - 8) x = ev.clientX - w - 14; if (y + h > innerHeight - 8) y = ev.clientY - h - 14; tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px"; }
const hideTip = () => { tip.hidden = true; };
$("lede").textContent = D.findings.lede;
$("meta").textContent = `${D.n_cells} runs (${D.n_judged} judged) · 8 tasks · 5 models · 16 strategies · one run per cell`;
for (const b of D.findings.bullets) { const li = document.createElement("li"); li.innerHTML = b; $("bullets").appendChild(li); }
for (const b of D.findings.caveats) { const li = document.createElement("li"); li.innerHTML = b; $("caveats").appendChild(li); }
for (const k in METRICS) { const b = document.createElement("button"); b.textContent = METRICS[k][0]; b.id = "m-" + k; b.setAttribute("aria-pressed", k === metric); b.onclick = () => { metric = k; document.querySelectorAll("#metric button").forEach(x => x.setAttribute("aria-pressed", x === b)); drawPanels(); drawFx(); }; $("metric").appendChild(b); }
$("legend").innerHTML = Object.keys(FAM).map(f => `<span><i class="sw" style="background:${COL[f]}"></i>${FAM[f]}</span>`).join("") +
  `<span>Effort: ● low &nbsp;■ high &nbsp;◆ max</span><span>Labelled dots are on the frontier; hover any dot</span>`;
function mark(g, x, y, c, ef) {
  let m;
  if (ef === "low") m = el("circle", {cx: x, cy: y, r: 4.6});
  else if (ef === "high") m = el("rect", {x: x - 4.3, y: y - 4.3, width: 8.6, height: 8.6, rx: 1.5});
  else m = el("rect", {x: x - 4.3, y: y - 4.3, width: 8.6, height: 8.6, rx: 1, transform: `rotate(45 ${x} ${y})`});
  m.setAttribute("fill", c); m.setAttribute("stroke", "var(--surface)"); m.setAttribute("stroke-width", 2); g.appendChild(m); return m;
}
function drawPanels() {
  const host = $("panels"); host.innerHTML = "";
  const all = D.configs.filter(c => c[metric] != null && c.cost > 0);
  const xs = all.map(c => Math.log10(c.cost)), x0 = Math.floor(Math.min(...xs) * 2) / 2, x1 = Math.ceil(Math.max(...xs) * 2) / 2;
  const ys = all.map(c => c[metric]); let y0 = Math.min(...ys), y1 = Math.max(...ys); const pad = (y1 - y0) * 0.08 || 0.05; y0 -= pad; y1 += pad;
  for (const m of MODELS) {
    const pts = all.filter(c => c.m === m); if (!pts.length) continue;
    const W = 460, H = 320, L = 40, R = 14, T = 10, B = 34;
    const X = v => L + (Math.log10(v) - x0) / (x1 - x0) * (W - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
    const p = document.createElement("div"); p.className = "panel"; p.innerHTML = `<h3>${m}</h3>`;
    const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${METRICS[metric][0]} against cost for ${m}`});
    for (let t = Math.ceil(x0); t <= x1; t++) { const x = X(10 ** t); svg.appendChild(el("line", {x1: x, x2: x, y1: T, y2: H - B, stroke: "var(--grid)"})); svg.appendChild(el("text", {x, y: H - B + 15, "text-anchor": "middle"}, fmt$(10 ** t))); }
    const step = metric === "elo" ? 100 : 0.1;
    for (let t = Math.ceil(y0 / step) * step; t <= y1 + 1e-9; t += step) { const y = Y(t); svg.appendChild(el("line", {x1: L, x2: W - R, y1: y, y2: y, stroke: "var(--grid)"})); svg.appendChild(el("text", {x: L - 6, y: y + 4, "text-anchor": "end"}, metric === "elo" ? t.toFixed(0) : t.toFixed(1))); }
    svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle"}, "cost per task, official prices"));
    const sorted = [...pts].sort((a, b) => a.cost - b.cost); let best = -1e9; const front = [];
    for (const c of sorted) if (c[metric] > best) { best = c[metric]; front.push(c); }
    if (front.length > 1) svg.appendChild(el("polyline", {points: front.map(c => `${X(c.cost)},${Y(c[metric])}`).join(" "), fill: "none", stroke: "var(--muted)", "stroke-width": 1.2, "stroke-dasharray": "3 3"}));
    const used = [];
    for (const c of pts) {
      const x = X(c.cost), y = Y(c[metric]); const mk = mark(svg, x, y, COL[c.f], c.e);
      const hit = el("circle", {cx: x, cy: y, r: 13, fill: "transparent"});
      hit.addEventListener("mousemove", ev => showTip(ev, `<b>${c.a}</b> · ${c.e} effort<br>${METRICS[metric][0]}: ${metric === "elo" ? c.elo : c[metric].toFixed(3)}<br>outcome pct ${f1(c.pct)} · judge ${f1(c.judge)} · Elo ${c.elo}<br>cost ${fmt$(c.cost)} (no cache ${fmt$(c.nocache)}; paid ${fmt$(c.disc)})<br>${c.turns} turns · ${c.agents} agents · ${Math.round((c.crit || c.wall) / 60)} min`));
      hit.addEventListener("mouseleave", hideTip); svg.appendChild(hit);
      if (front.includes(c)) { let ly = y - 9; while (used.some(u => Math.abs(u[0] - x) < 60 && Math.abs(u[1] - ly) < 11)) ly -= 11; used.push([x, ly]); svg.appendChild(el("text", {x: Math.min(x, W - R - 30), y: ly, "text-anchor": "middle", class: "lab"}, c.a + (c.e === "low" ? "" : " · " + c.e))); }
    }
    p.appendChild(svg); host.appendChild(p);
  }
}
const ORDER = ["restart3","plan-s","plan-l","plan-tool","plan2-s","plan2-l","plan2-tool","sub-avail","sub-enc","sub-orch","swarm3-notalk","swarm3","swarm6"].filter(a => D.effects[a]);
const FAMOF = a => a.startsWith("plan") ? "plan" : a.startsWith("sub") ? "subagents" : a.startsWith("swarm") ? "swarm" : "single";
function drawFx() {
  const svg = $("fx"); svg.innerHTML = ""; const key = metric === "elo" ? "rubric" : metric;
  const W = 980, row = 30, L = 120, R = 330, T = 26, H = T + ORDER.length * row + 30;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const vals = ORDER.flatMap(a => [D.effects[a][key], ...(D.effects[a][key + "_ci"] || [])]).filter(v => v != null);
  const lim = Math.max(0.1, Math.ceil(Math.max(...vals.map(Math.abs)) * 20) / 20);
  const X = v => L + (v + lim) / (2 * lim) * (W - L - R);
  for (let t = -lim; t <= lim + 1e-9; t += lim / 2) { svg.appendChild(el("line", {x1: X(t), x2: X(t), y1: T - 6, y2: H - 26, stroke: Math.abs(t) < 1e-9 ? "var(--muted)" : "var(--grid)"})); svg.appendChild(el("text", {x: X(t), y: H - 10, "text-anchor": "middle"}, (t > 0 ? "+" : "") + t.toFixed(2))); }
  const cols = [["cost ×", W - R + 60], ["weighted tokens ×", W - R + 150], ["time ×", W - R + 225], ["wins–losses", W - R + 305]];
  for (const [h, x] of cols) svg.appendChild(el("text", {x, y: 12, "text-anchor": "end"}, h));
  svg.appendChild(el("text", {x: X(0), y: 12, "text-anchor": "middle"}, "Δ " + METRICS[key][0].toLowerCase() + " vs single"));
  ORDER.forEach((a, i) => {
    const e = D.effects[a], y = T + i * row + row / 2, c = COL[FAMOF(a)];
    svg.appendChild(el("text", {x: L - 10, y: y + 4, "text-anchor": "end", class: "lab"}, a));
    const ci = e[key + "_ci"]; if (ci) svg.appendChild(el("line", {x1: X(Math.max(-lim, ci[0])), x2: X(Math.min(lim, ci[1])), y1: y, y2: y, stroke: c, "stroke-width": 2, "stroke-linecap": "round"}));
    if (e[key] != null) { const m = el("circle", {cx: X(e[key]), cy: y, r: 5.5, fill: c, stroke: "var(--surface)", "stroke-width": 2}); svg.appendChild(m); }
    const t = [e.cost_x == null ? "–" : e.cost_x.toFixed(1), e.wtok_x == null ? "–" : e.wtok_x.toFixed(1), e.time_x == null ? "–" : e.time_x.toFixed(2), `${e.wins}–${e.losses}`];
    t.forEach((s, k) => svg.appendChild(el("text", {x: cols[k][1], y: y + 4, "text-anchor": "end", class: "lab"}, s)));
    const hit = el("rect", {x: L, y: y - row / 2, width: W - L - R, height: row, fill: "transparent"});
    hit.addEventListener("mousemove", ev => showTip(ev, `<b>${a}</b> vs single (n=${e.n})<br>Δ rubric ${f2(e.rubric)} · Δ outcome pct ${f2(e.pct)} · Δ judge ${f2(e.judge)}<br>95% interval ${ci ? f2(ci[0]) + " to " + f2(ci[1]) : "–"}`)); hit.addEventListener("mouseleave", hideTip); svg.appendChild(hit);
  });
}
function heat() {
  const t = $("heat"); let h = `<tr><th class="l">strategy</th>` + D.tasks.map(x => `<th>${x}</th>`).join("") + `<th>all</th></tr>`;
  for (const a of ORDER) { const e = D.effects[a]; h += `<tr><td class="l">${a}</td>` + D.tasks.map(x => { const v = e.by_task[x]; if (v == null) return "<td>–</td>"; const al = Math.min(0.55, Math.abs(v) * 1.4); return `<td style="background:color-mix(in srgb, var(${v >= 0 ? "--pos" : "--neg"}) ${Math.round(al * 100)}%, transparent)">${f2(v)}</td>`; }).join("") + `<td><b>${f2(e.pct)}</b></td></tr>`; }
  t.innerHTML = h;
}
function p3() {
  const host = $("tables");
  for (const x of (D.extra.tables || [])) {
    const sec = document.createElement("section");
    sec.innerHTML = `<h2>${x.title}</h2><p class="muted small">${x.note || ""}</p><div class="scroll"><table><tr>${x.head.map((h, i) => `<th${i ? "" : ' class="l"'}>${h}</th>`).join("")}</tr>` +
      x.rows.map(r => `<tr>${r.map((v, i) => `<td${i ? "" : ' class="l"'}>${v}</td>`).join("")}</tr>`).join("") + `</table></div>`;
    host.appendChild(sec);
  }
}
function swarmT() {
  const tags = ["CLAIM","RESULT","WRONG","DEAD_END","PROPOSE","NOTE"]; let h = `<tr><th class="l">swarm</th><th>runs</th><th>board posts / run</th>` + tags.map(t => `<th>${t}</th>`).join("") + `</tr>`;
  for (const k of Object.keys(D.swarm).sort()) { const s = D.swarm[k]; h += `<tr><td class="l">${k}</td><td>${s.n}</td><td>${s.posts}</td>` + tags.map(t => `<td>${s.tags[t] ?? 0}</td>`).join("") + `</tr>`; }
  $("swarm").innerHTML = h;
}
function allT() {
  const rows = [...D.configs].sort((a, b) => (b.rubric ?? -1) - (a.rubric ?? -1));
  $("all").innerHTML = `<tr><th class="l">model</th><th class="l">effort</th><th class="l">strategy</th><th>rubric</th><th>outcome pct</th><th>judge</th><th>Elo</th><th>cost (official)</th><th>no cache</th><th>paid</th><th>weighted tok</th><th>turns</th><th>min</th></tr>` +
    rows.map(c => `<tr><td class="l">${c.m}</td><td class="l">${c.e}</td><td class="l">${c.a}</td><td>${f1(c.rubric)}</td><td>${f1(c.pct)}</td><td>${f1(c.judge)}</td><td>${c.elo}</td><td>${fmt$(c.cost)}</td><td>${fmt$(c.nocache)}</td><td>${fmt$(c.disc)}</td><td>${c.wtok ? (c.wtok / 1e3).toFixed(0) + "k" : "–"}</td><td>${c.turns ?? "–"}</td><td>${c.crit ? Math.round(c.crit / 60) : "–"}</td></tr>`).join("");
}
drawPanels(); drawFx(); heat(); p3(); swarmT(); allT();
</script>
"""
(ROOT / "results" / "report.html").write_text(HTML.replace("__DATA__", json.dumps(DATA)))
print("wrote results/report.html", len(HTML) + len(json.dumps(DATA)), "bytes")
