"""Build the results page from results/summary.json and results/findings.json.
Writes results/report.html (fragment, for publishing as an artifact) and docs/index.html (full document, for GitHub Pages)."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text())
F = json.loads((ROOT / "results" / "findings.json").read_text())
X = S.get("extra", {})

def r3(x):
    return None if x is None else round(x, 4)

configs = [dict(m=c["model"], e=c["effort"], a=c["adapt"], f=c["family"], n=c["n"], rubric=r3(c["rubric"]), pct=r3(c["pct"]), judge=r3(c["judge"]), elo=c["elo"],
                cost=r3(c["cost"]), nocache=r3(c["cost_nocache"]), disc=r3(c["cost_disc"]), wtok=c["wtok"] and round(c["wtok"]), turns=c["turns"] and round(c["turns"]),
                min=(c["crit_s"] or c["wall_s"]) and round((c["crit_s"] or c["wall_s"]) / 60)) for c in S["configs"] if c["n"] >= 8]
effects = {a: dict(pct=r3(e["d_pct"]), by_task={k: r3(v) for k, v in e["by_task"].items()}, n=e["n"]) for a, e in S["effects"].items()}
DATA = dict(configs=configs, effects=effects, tasks=sorted({c["task"] for c in S["cells"]}), spend=X.get("spend", []), proto=X.get("proto", []),
            effort=X.get("effort", {}), deleg=X.get("delegations", {}), n_cells=S["n_cells"], F=F)

BODY = r"""<title>Test-Time Compute Frontier</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap">
<style>
/* layout: one reading column; each section is a claim, one chart, and at most a short paragraph */
:root{--surface:#fdf3ff;--low:#f9ecff;--container:#f3e2ff;--high:#efdbff;--fg:#39264c;--muted:#67537c;--outline:#846e99;--rule:#bca4d2;
 --primary:#6b34d8;--tertiary:#9d365b;--s-plan:#6b34d8;--s-sub:#c2410c;--s-swarm:#00917a;--s-single:#67537c;--pos:#6b34d8;--neg:#c2410c;
 --font:"Figtree",system-ui,-apple-system,"Segoe UI",sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--surface:#170529;--low:#1d0832;--container:#240e3b;--high:#2b1344;--fg:#f2dfff;--muted:#baa2cf;--outline:#826d97;--rule:#534067;
 --primary:#ba9eff;--tertiary:#ff97b5;--s-plan:#9f7dff;--s-sub:#d5822a;--s-swarm:#1fb095;--s-single:#baa2cf;--pos:#9f7dff;--neg:#d5822a;color-scheme:dark}}
:root[data-theme="dark"]{--surface:#170529;--low:#1d0832;--container:#240e3b;--high:#2b1344;--fg:#f2dfff;--muted:#baa2cf;--outline:#826d97;--rule:#534067;
 --primary:#ba9eff;--tertiary:#ff97b5;--s-plan:#9f7dff;--s-sub:#d5822a;--s-swarm:#1fb095;--s-single:#baa2cf;--pos:#9f7dff;--neg:#d5822a;color-scheme:dark}
body{background:var(--surface);color:var(--fg);font-family:var(--font);font-size:16px;line-height:1.55}
.wrap{max-width:860px;margin:0 auto;padding-block:44px 72px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:52px}
h1{font-size:clamp(30px,5vw,44px);line-height:1.08;margin:0;font-weight:700;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:clamp(21px,3vw,26px);line-height:1.2;margin:0;font-weight:600;letter-spacing:-.01em;text-wrap:balance}
h3{font-size:16px;margin:0;font-weight:600}
p{margin:0;max-width:66ch}
.lede{font-size:19px;line-height:1.5}
.kicker{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--primary);font-weight:600}
section,header{display:flex;flex-direction:column;gap:16px}
.note{color:var(--muted);font-size:14px}
.fig{background:var(--low);border-radius:16px;padding:16px 14px 10px;min-width:0}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:20px}
.two>div{display:flex;flex-direction:column;gap:10px;min-width:0}
svg{display:block;width:100%;height:auto;overflow:visible}
svg text{font-family:var(--font);fill:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
svg text.lab{fill:var(--fg)} svg text.b{fill:var(--fg);font-weight:600}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:11px;height:11px;border-radius:50%;display:inline-block}
.seg{display:inline-flex;border:1px solid var(--rule);border-radius:999px;overflow:hidden;align-self:flex-start}
.seg button{font:inherit;font-size:13px;padding:6px 14px;border:0;background:transparent;color:var(--fg);cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--primary);color:var(--surface)}
.seg button:focus-visible{outline:2px solid var(--tertiary);outline-offset:-2px}
.scroll{overflow-x:auto;border-radius:16px;background:var(--low)}
table{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;text-align:right;white-space:nowrap}
tr+tr td{border-top:1px solid var(--container)}
th{font-weight:600;color:var(--muted);font-size:12.5px}
th:first-child,td:first-child,.l{text-align:left}
ul{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;max-width:68ch}
a{color:var(--primary)}
details summary{cursor:pointer;font-weight:600}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--surface);padding:8px 11px;border-radius:10px;font-size:12.5px;line-height:1.45;max-width:270px;z-index:20;font-variant-numeric:tabular-nums}
[hidden]{display:none!important}
code{font-size:.9em;background:var(--container);padding:1px 6px;border-radius:6px}
</style>
<div class="wrap">
<header>
 <div class="kicker" id="kicker"></div>
 <h1 id="title"></h1>
 <p class="lede" id="lede"></p>
</header>
<section><h2 id="h1"></h2><p id="p1"></p>
 <div class="seg" id="metric" role="group" aria-label="Vertical axis"></div>
 <div class="fig"><div class="legend" id="lg1"></div><svg id="c1" role="img" aria-label="Every configuration: cost per task against performance"></svg></div>
 <p class="note" id="n1"></p></section>
<section><h2 id="h2"></h2><p id="p2"></p>
 <div class="fig"><svg id="c2" role="img" aria-label="Gain over a single agent against token multiple, by strategy"></svg></div>
 <p class="note" id="n2"></p></section>
<section id="protosec"><h2 id="h3"></h2><p id="p3"></p>
 <div class="fig"><svg id="c3" role="img" aria-label="Swarm designs on three tasks with repeat seeds"></svg></div>
 <p class="note" id="n3"></p></section>
<section><h2 id="h4"></h2>
 <div class="two"><div><h3 id="h4a"></h3><p id="p4a"></p><div class="fig"><svg id="c4a" role="img" aria-label="Delegations per run by how strongly delegation was prompted"></svg></div></div>
 <div><h3 id="h4b"></h3><p id="p4b"></p><div class="fig"><svg id="c4b" role="img" aria-label="Single-agent performance by reasoning effort"></svg></div></div></div>
 <div class="two"><div><h3 id="h4c"></h3><p id="p4c"></p></div><div><h3 id="h4d"></h3><p id="p4d"></p></div></div></section>
<section><h2 id="h5"></h2><p id="p5"></p><div class="scroll"><table id="heat"></table></div></section>
<section><h2>How this was measured</h2><ul id="methods"></ul></section>
<section><h2>Limits</h2><ul id="limits"></ul></section>
<section><details><summary>Every configuration</summary><div class="scroll" style="margin-top:12px"><table id="all"></table></div></details>
 <p class="note" id="links"></p></section>
</div>
<div id="tip" hidden></div>
<script>
const D = __DATA__, F = D.F;
const $ = id => document.getElementById(id), NS = "http://www.w3.org/2000/svg";
const el = (t, a = {}, txt) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
const COL = {single: "var(--s-single)", plan: "var(--s-plan)", subagents: "var(--s-sub)", swarm: "var(--s-swarm)"};
const FAM = {single: "single agent, restarts", plan: "idea tournament", subagents: "subagents", swarm: "swarm"};
const famOf = a => a.startsWith("plan") || a === "mix-plan" ? "plan" : a.startsWith("sub") || a === "mix-orch" ? "subagents" : (a.startsWith("swarm") || a.startsWith("iso") || ["lanes3","relay3x2","pull3"].includes(a)) ? "swarm" : "single";
const NAME = {"restart3":"3 fresh sessions","restart6":"6 fresh sessions","restart12":"12 fresh sessions","restart24":"24 fresh sessions","single":"single agent","plan-s":"tournament, small","plan-l":"tournament, large","plan-tool":"tournament as tool",
 "plan2-s":"v2 small","plan2-l":"v2 large","plan2-tool":"v2 as tool","sub-avail":"subagents available","sub-enc":"subagents encouraged","sub-orch":"orchestrator","swarm3":"swarm of 3","swarm6":"swarm of 6","swarm3-notalk":"swarm of 3, no talk",
 "iso3":"3 isolated + select","iso3-relay":"3 isolated, relay, select","iso3-lanes":"3 isolated, assigned bets","lanes3":"swarm, assigned lanes","relay3x2":"swarm, fresh at half time","pull3":"swarm, pull-only board","mix-plan":"GLM plans","mix-orch":"GLM leads"};
const nm = a => NAME[a] || a;
const fmt$ = v => v == null ? "–" : v >= 1 ? "$" + v.toFixed(2) : v >= 0.01 ? "$" + v.toFixed(3) : "$" + v.toFixed(4);
const sg = v => v == null ? "–" : (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(2);
const tip = $("tip");
function showTip(ev, html) { tip.innerHTML = html; tip.hidden = false; const w = tip.offsetWidth, h = tip.offsetHeight; let x = ev.clientX + 14, y = ev.clientY + 14; if (x + w > innerWidth - 8) x = ev.clientX - w - 14; if (y + h > innerHeight - 8) y = ev.clientY - h - 14; tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px"; }
const hideTip = () => { tip.hidden = true; };
function hover(node, html) { node.addEventListener("mousemove", ev => showTip(ev, html)); node.addEventListener("mouseleave", hideTip); node.addEventListener("click", ev => showTip(ev, html)); }
for (const k of ["kicker","title","lede","h1","p1","n1","h2","p2","n2","h3","p3","n3","h4","h4a","p4a","h4b","p4b","h4c","p4c","h4d","p4d","h5","p5","links"]) if ($(k)) $(k).innerHTML = F[k] || "";
for (const k of ["methods","limits"]) for (const b of F[k] || []) { const li = document.createElement("li"); li.innerHTML = b; $(k).appendChild(li); }

/* ---- 1. every configuration; models form clusters */
const METRICS = {rubric: "Rubric", pct: "Outcome only", judge: "Judge only", elo: "Elo"};
let metric = "rubric";
for (const k in METRICS) { const b = document.createElement("button"); b.textContent = METRICS[k]; b.id = "m-" + k; b.setAttribute("aria-pressed", k === metric); b.onclick = () => { metric = k; document.querySelectorAll("#metric button").forEach(x => x.setAttribute("aria-pressed", x === b)); chart1(); }; $("metric").appendChild(b); }
$("lg1").innerHTML = Object.keys(FAM).map(f => `<span><i class="sw" style="background:${COL[f]}"></i>${FAM[f]}</span>`).join("") + `<span>● low effort &nbsp;■ high &nbsp;◆ max</span>`;
function mark(g, x, y, c, ef, r = 5) {
  const m = ef === "low" ? el("circle", {cx: x, cy: y, r}) : ef === "high" ? el("rect", {x: x - r + .4, y: y - r + .4, width: 2 * r - .8, height: 2 * r - .8, rx: 1.5}) : el("rect", {x: x - r + .6, y: y - r + .6, width: 2 * r - 1.2, height: 2 * r - 1.2, rx: 1, transform: `rotate(45 ${x} ${y})`});
  m.setAttribute("fill", c); m.setAttribute("stroke", "var(--low)"); m.setAttribute("stroke-width", 2); g.appendChild(m); return m;
}
function hull(pts) { pts = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]); if (pts.length < 3) return pts; const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); const lo = [], up = [];
  for (const p of pts) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
  for (const p of [...pts].reverse()) { while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
  return lo.slice(0, -1).concat(up.slice(0, -1)); }
function chart1() {
  const svg = $("c1"); svg.innerHTML = ""; const W = 820, H = 470, L = 44, R = 16, T = 14, B = 40; svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const pts = D.configs.filter(c => c[metric] != null && c.cost > 0);
  const xs = pts.map(c => Math.log10(c.cost)), x0 = Math.floor(Math.min(...xs) * 2) / 2 - .1, x1 = Math.ceil(Math.max(...xs) * 2) / 2 + .05;
  let y0 = Math.min(...pts.map(c => c[metric])), y1 = Math.max(...pts.map(c => c[metric])); const pad = (y1 - y0) * .1; y0 -= pad; y1 += pad;
  const Xp = v => L + (Math.log10(v) - x0) / (x1 - x0) * (W - L - R), Yp = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  for (const t of [0.01, 0.03, 0.1, 0.3, 1, 3]) if (Math.log10(t) >= x0 && Math.log10(t) <= x1) { svg.appendChild(el("line", {x1: Xp(t), x2: Xp(t), y1: T, y2: H - B, stroke: "var(--container)"})); svg.appendChild(el("text", {x: Xp(t), y: H - B + 17, "text-anchor": "middle"}, fmt$(t))); }
  const step = metric === "elo" ? 100 : 0.1;
  for (let t = Math.ceil(y0 / step) * step; t <= y1 + 1e-9; t += step) { svg.appendChild(el("line", {x1: L, x2: W - R, y1: Yp(t), y2: Yp(t), stroke: "var(--container)"})); svg.appendChild(el("text", {x: L - 7, y: Yp(t) + 4, "text-anchor": "end"}, metric === "elo" ? t.toFixed(0) : t.toFixed(1))); }
  svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 5, "text-anchor": "middle"}, "cost per task at official list prices (log scale)"));
  const models = [...new Set(pts.map(c => c.m))];
  for (const m of models) { const P = pts.filter(c => c.m === m).map(c => [Xp(c.cost), Yp(c[metric])]); const cx = P.reduce((s, p) => s + p[0], 0) / P.length, cy = P.reduce((s, p) => s + p[1], 0) / P.length;
    const h = hull(P).map(p => { const dx = p[0] - cx, dy = p[1] - cy, d = Math.hypot(dx, dy) || 1; return [p[0] + dx / d * 14, p[1] + dy / d * 14]; });
    if (h.length >= 3) svg.appendChild(el("polygon", {points: h.map(p => p.join(",")).join(" "), fill: "var(--container)", "fill-opacity": .55, stroke: "var(--rule)", "stroke-width": 1, "stroke-linejoin": "round"}));
    const top = Math.min(...P.map(p => p[1])); svg.appendChild(el("text", {x: Math.min(Math.max(cx, L + 60), W - R - 60), y: Math.max(T + 10, top - 22), "text-anchor": "middle", class: "b"}, m)); }
  for (const c of pts) { const x = Xp(c.cost), y = Yp(c[metric]); mark(svg, x, y, COL[c.f], c.e);
    const hit = el("circle", {cx: x, cy: y, r: 13, fill: "transparent"}); svg.appendChild(hit);
    hover(hit, `<b>${c.m}</b><br>${nm(c.a)} · ${c.e} effort<br>rubric ${c.rubric?.toFixed(2) ?? "–"} · outcome ${c.pct.toFixed(2)} · judge ${c.judge?.toFixed(2) ?? "–"} · Elo ${c.elo}<br>${fmt$(c.cost)} per task (no cache ${fmt$(c.nocache)}; paid ${fmt$(c.disc)})<br>${c.turns} turns · ${c.min} min`); }
}
/* ---- 2. gain over a single agent against token multiple (matched-budget view) */
function chart2() {
  const svg = $("c2"); svg.innerHTML = ""; const S = D.spend; if (!S.length) return;
  const W = 820, H = 440, L = 48, R = 150, T = 16, B = 42; svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const xmax = Math.max(8, ...S.map(s => s.x)) * 1.15, Xp = v => L + Math.log2(v / 0.9) / Math.log2(xmax / 0.9) * (W - L - R);
  const lim = Math.max(.5, Math.ceil(Math.max(...S.map(s => Math.max(Math.abs(s.hi), Math.abs(s.lo)))) * 10) / 10), Yp = v => T + (1 - (v + .25) / (lim + .25)) * (H - T - B);
  for (const t of [1, 2, 4, 8, 16]) if (t < xmax) { svg.appendChild(el("line", {x1: Xp(t), x2: Xp(t), y1: T, y2: H - B, stroke: "var(--container)"})); svg.appendChild(el("text", {x: Xp(t), y: H - B + 17, "text-anchor": "middle"}, t + "×")); }
  for (let t = -.2; t <= lim + 1e-9; t += .2) { svg.appendChild(el("line", {x1: L, x2: W - R, y1: Yp(t), y2: Yp(t), stroke: Math.abs(t) < 1e-9 ? "var(--outline)" : "var(--container)"})); svg.appendChild(el("text", {x: L - 7, y: Yp(t) + 4, "text-anchor": "end"}, sg(t))); }
  svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 5, "text-anchor": "middle"}, "weighted tokens, as a multiple of one single-agent run"));
  const curve = [{x: 1, d: 0, adapt: "single"}].concat(S.filter(s => s.adapt.startsWith("restart")).sort((a, b) => a.x - b.x));
  if (curve.length > 2) { svg.appendChild(el("polyline", {points: curve.map(s => `${Xp(s.x)},${Yp(s.d)}`).join(" "), fill: "none", stroke: "var(--s-single)", "stroke-width": 2, "stroke-linejoin": "round"}));
    const last = curve[curve.length - 1]; svg.appendChild(el("text", {x: Xp(last.x) + 10, y: Yp(last.d) + 4, class: "b"}, "one agent, restarted")); }
  mark(svg, Xp(1), Yp(0), COL.single, "low", 5);
  const used = [];
  for (const s of [...S].sort((a, b) => b.d - a.d)) { const f = famOf(s.adapt), x = Xp(s.x), y = Yp(s.d), isR = s.adapt.startsWith("restart");
    svg.appendChild(el("line", {x1: x, x2: x, y1: Yp(Math.min(lim, s.hi)), y2: Yp(Math.max(-.25, s.lo)), stroke: COL[f], "stroke-width": 1.5, "stroke-opacity": .45, "stroke-linecap": "round"}));
    mark(svg, x, y, COL[f], "low", 6);
    let ly = y + 4, lx = x + 10, k = 0; while (used.some(u => Math.abs(u[0] - lx) < 150 && Math.abs(u[1] - ly) < 14)) { k++; ly = y + 4 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 14; } used.push([lx, ly]);
    svg.appendChild(el("text", {x: lx, y: ly, class: "lab"}, isR ? s.adapt.replace("restart", "") + " sessions" : nm(s.adapt)));
    const hit = el("circle", {cx: x, cy: y, r: 14, fill: "transparent"}); svg.appendChild(hit);
    hover(hit, `<b>${nm(s.adapt)}</b><br>gain over single agent ${sg(s.d)} outcome percentile<br>95% interval ${sg(s.lo)} to ${sg(s.hi)} · ${s.wins}–${s.losses} over ${s.n} pairs<br>${s.x.toFixed(2)}× weighted tokens · ${s.cost_x.toFixed(2)}× cost · ${s.time_x.toFixed(2)}× time`); }
}
/* ---- 3. swarm designs with repeat seeds */
function chart3() {
  const P = [...D.proto].sort((a, b) => b.pct - a.pct); if (!P.length) { $("protosec").hidden = true; return; }
  const svg = $("c3"); svg.innerHTML = ""; const row = 27, W = 820, L = 190, R = 210, T = 26, H = T + P.length * row + 30; svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const Xp = v => L + v * (W - L - R);
  for (let t = 0; t <= 1.001; t += .25) { svg.appendChild(el("line", {x1: Xp(t), x2: Xp(t), y1: T - 4, y2: H - 26, stroke: "var(--container)"})); svg.appendChild(el("text", {x: Xp(t), y: H - 9, "text-anchor": "middle"}, t.toFixed(2))); }
  [["tokens", W - R + 70], ["cost", W - R + 135], ["minutes", W - R + 200]].forEach(([h, x]) => svg.appendChild(el("text", {x, y: 12, "text-anchor": "end"}, h)));
  svg.appendChild(el("text", {x: Xp(.5), y: 12, "text-anchor": "middle"}, "mean outcome percentile (line = 95% interval)"));
  P.forEach((p, i) => { const y = T + i * row + row / 2, c = COL[famOf(p.adapt)];
    svg.appendChild(el("text", {x: L - 10, y: y + 4, "text-anchor": "end", class: "lab"}, nm(p.adapt)));
    svg.appendChild(el("line", {x1: Xp(Math.max(0, p.lo)), x2: Xp(Math.min(1, p.hi)), y1: y, y2: y, stroke: c, "stroke-width": 2, "stroke-opacity": .5, "stroke-linecap": "round"}));
    mark(svg, Xp(p.pct), y, c, "low", 6);
    [(p.wtok / 1e3).toFixed(0) + "k", fmt$(p.cost), p.minutes.toFixed(0)].forEach((s, k) => svg.appendChild(el("text", {x: W - R + 70 + 65 * k, y: y + 4, "text-anchor": "end", class: "lab"}, s)));
    const hit = el("rect", {x: L, y: y - row / 2, width: W - L - R, height: row, fill: "transparent"}); svg.appendChild(hit);
    hover(hit, `<b>${nm(p.adapt)}</b> · ${p.n} runs<br>outcome percentile ${p.pct.toFixed(2)} (${p.lo.toFixed(2)} to ${p.hi.toFixed(2)})<br>` + Object.entries(p.by_task).map(([t, v]) => `${t} ${v == null ? "–" : v.toFixed(2)}`).join(" · ")); });
}
/* ---- 4a. delegation is used only when it is the only option */
function chart4a() {
  const svg = $("c4a"); const rows = [["available", D.deleg["sub-avail"]], ["encouraged", D.deleg["sub-enc"]], ["only option", D.deleg["sub-orch"]]].filter(r => r[1] != null); if (!rows.length) return;
  const W = 400, row = 34, L = 96, R = 44, T = 6, H = T + rows.length * row + 4; svg.setAttribute("viewBox", `0 0 ${W} ${H}`); const mx = Math.max(...rows.map(r => r[1]), 1);
  rows.forEach(([n, v], i) => { const y = T + i * row; svg.appendChild(el("text", {x: L - 10, y: y + 20, "text-anchor": "end", class: "lab"}, n));
    const w = Math.max(2, v / mx * (W - L - R)); svg.appendChild(el("rect", {x: L, y: y + 7, width: w, height: 18, rx: 4, fill: "var(--s-sub)"})); svg.appendChild(el("text", {x: L + w + 8, y: y + 20, class: "b"}, v.toFixed(1))); });
}
/* ---- 4b. effort */
function chart4b() {
  const svg = $("c4b"); const M = Object.entries(D.effort); if (!M.length) return; const W = 400, H = 230, L = 34, R = 118, T = 12, B = 30; svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const E = ["low", "high", "max"], Xp = i => L + i * (W - L - R) / 2, Yp = v => T + (1 - v) * (H - T - B);
  E.forEach((e, i) => svg.appendChild(el("text", {x: Xp(i), y: H - 8, "text-anchor": "middle"}, e)));
  for (const t of [0, .25, .5, .75, 1]) { svg.appendChild(el("line", {x1: L, x2: W - R, y1: Yp(t), y2: Yp(t), stroke: "var(--container)"})); svg.appendChild(el("text", {x: L - 6, y: Yp(t) + 4, "text-anchor": "end"}, t.toFixed(2))); }
  const ends = [];
  for (const [m, v] of M) { const pts = E.map((e, i) => v[e] ? [Xp(i), Yp(v[e].pct), v[e]] : null).filter(Boolean); const up = pts.length > 1 && pts[1][2].pct >= pts[0][2].pct; const c = up ? "var(--s-plan)" : "var(--s-sub)";
    svg.appendChild(el("polyline", {points: pts.map(p => p[0] + "," + p[1]).join(" "), fill: "none", stroke: c, "stroke-width": 2}));
    pts.forEach(p => { const d = el("circle", {cx: p[0], cy: p[1], r: 4.5, fill: c, stroke: "var(--low)", "stroke-width": 2}); svg.appendChild(d); hover(d, `<b>${m}</b><br>outcome percentile ${p[2].pct.toFixed(2)}<br>${fmt$(p[2].cost)} per task`); });
    const last = pts[pts.length - 1]; let ly = last[1] + 4; while (ends.some(u => Math.abs(u - ly) < 13)) ly += 13; ends.push(ly); svg.appendChild(el("text", {x: last[0] + 9, y: ly, class: "lab"}, m.replace("-v4.1-flash", "").replace("-1.0", ""))); }
}
/* ---- 5. by task */
function heat() {
  const order = ["restart3","plan-s","plan-l","plan-tool","sub-avail","sub-enc","sub-orch","swarm3-notalk","swarm3","swarm6"].filter(a => D.effects[a]);
  let h = `<tr><th class="l">strategy</th>` + D.tasks.map(x => `<th>${x}</th>`).join("") + `<th>all</th></tr>`;
  for (const a of order) { const e = D.effects[a]; h += `<tr><td class="l">${nm(a)}</td>` + D.tasks.map(x => { const v = e.by_task[x]; if (v == null) return "<td>–</td>"; const al = Math.min(.6, Math.abs(v) * 1.3);
    return `<td style="background:color-mix(in srgb, var(${v >= 0 ? "--pos" : "--neg"}) ${Math.round(al * 100)}%, transparent)">${sg(v)}</td>`; }).join("") + `<td><b>${sg(e.pct)}</b></td></tr>`; }
  $("heat").innerHTML = h;
}
function allT() {
  const rows = [...D.configs].sort((a, b) => (b.rubric ?? -1) - (a.rubric ?? -1));
  $("all").innerHTML = `<tr><th class="l">model</th><th class="l">effort</th><th class="l">strategy</th><th>rubric</th><th>outcome</th><th>judge</th><th>Elo</th><th>cost</th><th>no cache</th><th>paid</th><th>weighted tokens</th><th>turns</th><th>min</th></tr>` +
    rows.map(c => `<tr><td class="l">${c.m}</td><td class="l">${c.e}</td><td class="l">${nm(c.a)}</td><td>${c.rubric?.toFixed(2) ?? "–"}</td><td>${c.pct.toFixed(2)}</td><td>${c.judge?.toFixed(2) ?? "–"}</td><td>${c.elo}</td><td>${fmt$(c.cost)}</td><td>${fmt$(c.nocache)}</td><td>${fmt$(c.disc)}</td><td>${c.wtok ? (c.wtok / 1e3).toFixed(0) + "k" : "–"}</td><td>${c.turns ?? "–"}</td><td>${c.min ?? "–"}</td></tr>`).join("");
}
chart1(); chart2(); chart3(); chart4a(); chart4b(); heat(); allT();
</script>
"""
body = BODY.replace("__DATA__", json.dumps(DATA))
(ROOT / "results" / "report.html").write_text(body)
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "index.html").write_text('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                                          '<style>html{color-scheme:light dark}body{margin:0}</style>\n</head>\n<body>\n' + body + "\n</body>\n</html>\n")
print("wrote results/report.html and docs/index.html", len(body), "bytes")
