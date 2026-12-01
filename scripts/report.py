"""Build the results page from results/summary.json and results/findings.json.
Writes results/report.html (fragment, for publishing as an artifact) and docs/index.html (full document, for GitHub Pages)."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text())
F = json.loads((ROOT / "results" / "findings.json").read_text())
X = S.get("extra", {})
r3 = lambda x: None if x is None else round(x, 4)
cfg = [dict(m=c["model"], e=c["effort"], a=c["adapt"], n=c["n"], y=r3(c["rubric"]), pct=r3(c["pct"]), judge=r3(c["judge"]), elo=c["elo"], x=r3(c["cost"]),
            nocache=r3(c["cost_nocache"]), disc=r3(c["cost_disc"]), turns=c["turns"] and round(c["turns"]), min=(c["crit_s"] or c["wall_s"]) and round((c["crit_s"] or c["wall_s"]) / 60))
       for c in S["configs"] if c["rubric"] is not None and c["n"] >= 5]
proto = [dict(a=p["adapt"], n=p["n"], y=r3(p["rubric"]), lo=r3(p["rlo"]), hi=r3(p["rhi"]), pct=r3(p["pct"]), x=r3(p["cost"]), min=round(p["minutes"])) for p in X.get("proto", [])]
effects = {a: dict(pct=r3(e["d_pct"]), by_task={k: r3(v) for k, v in e["by_task"].items()}) for a, e in S["effects"].items()}
tj = ROOT / "results" / "trajectory_restart12.json"
traj = {}
if tj.exists():
    for r in json.loads(tj.read_text()):
        traj.setdefault(r["task"], []).append([None if x is None else round(x["score"], 3) for x in r["traj"]])
ptask = {t: [dict(a=p["a"], n=p["n"], y=r3(p["y"]), lo=r3(p["lo"]), hi=r3(p["hi"]), x=r3(p["x"]), min=p["min"]) for p in v] for t, v in X.get("proto_task", {}).items()}
cells = [dict(m=c["model"], e=c["effort"], a=c["adapt"], t=c["task"], u=r3(c.get("unit")), x=r3(c["cost"]), j=r3(c["judge"]))
         for c in S["cells"] if c.get("seed", 0) == 0 and c["model"] in ("deepseek-v4.1-flash", "glm-5.3") and c["effort"] in ("low", "high") and not c["adapt"].startswith("mix")
         and c["adapt"] not in ("iso3", "iso3-relay", "iso3-lanes", "lanes3", "relay3x2", "pull3", "long6", "long12") and c.get("unit") is not None]
FREE = json.loads((ROOT / "results" / "free_wave_chart.json").read_text()) if (ROOT / "results" / "free_wave_chart.json").exists() else {}
DATA = dict(free=FREE, curves=X.get("curves", {}), cells=cells, traj=traj, ptask=ptask, cfg=cfg, proto=proto, effects=effects, tasks=sorted({c["task"] for c in S["cells"]}), F=F)

BODY = r"""<title>Test-Time Compute Frontier</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap">
<style>
/* layout: one column, three charts on the same axes (cost per task, score), then five one-line findings */
:root{--surface:#fdf3ff;--low:#f9ecff;--container:#f3e2ff;--fg:#39264c;--muted:#67537c;--outline:#846e99;--rule:#bca4d2;--primary:#6b34d8;--tertiary:#9d365b;
 --s-plan:#6b34d8;--s-sub:#c2410c;--s-swarm:#00917a;--s-single:#39264c;--pos:#6b34d8;--neg:#c2410c;--font:"Figtree",system-ui,-apple-system,"Segoe UI",sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--surface:#170529;--low:#1d0832;--container:#240e3b;--fg:#f2dfff;--muted:#baa2cf;--outline:#826d97;--rule:#534067;--primary:#ba9eff;--tertiary:#ff97b5;
 --s-plan:#9f7dff;--s-sub:#d5822a;--s-swarm:#1fb095;--s-single:#f2dfff;--pos:#9f7dff;--neg:#d5822a;color-scheme:dark}}
:root[data-theme="dark"]{--surface:#170529;--low:#1d0832;--container:#240e3b;--fg:#f2dfff;--muted:#baa2cf;--outline:#826d97;--rule:#534067;--primary:#ba9eff;--tertiary:#ff97b5;
 --s-plan:#9f7dff;--s-sub:#d5822a;--s-swarm:#1fb095;--s-single:#f2dfff;--pos:#9f7dff;--neg:#d5822a;color-scheme:dark}
body{background:var(--surface);color:var(--fg);font-family:var(--font);font-size:16px;line-height:1.5}
.wrap{max-width:880px;margin:0 auto;padding-block:40px 64px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:44px}
h1{font-size:clamp(30px,5.2vw,46px);line-height:1.05;margin:0;font-weight:700;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:clamp(19px,2.6vw,23px);line-height:1.2;margin:0;font-weight:600;text-wrap:balance}
p{margin:0;max-width:62ch}.lede{font-size:19px}
.kicker{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--primary);font-weight:600}
section,header{display:flex;flex-direction:column;gap:12px}
.note{color:var(--muted);font-size:13.5px}
.fig{background:var(--low);border-radius:16px;padding:14px 12px 8px;min-width:0}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:14px}
.pair h3,.tri h3{margin:0 0 4px 4px;font-size:14px;font-weight:600}
.tri{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:12px}
svg{display:block;width:100%;height:auto;overflow:visible}
svg text{font-family:var(--font);fill:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
svg text.lab,svg text.b{fill:var(--fg);paint-order:stroke;stroke:var(--low);stroke-width:3.5px;stroke-linejoin:round} svg text.b{font-weight:600}
.legend{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:11px;height:11px;border-radius:50%;display:inline-block}
.row{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;justify-content:space-between}
.seg{display:inline-flex;border:1px solid var(--rule);border-radius:999px;overflow:hidden}
.seg button{font:inherit;font-size:13px;padding:5px 14px;border:0;background:transparent;color:var(--fg);cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--primary);color:var(--surface)}
.seg button:focus-visible{outline:2px solid var(--tertiary);outline-offset:-2px}
ol.find{margin:0;padding:0;list-style:none;display:flex;flex-direction:column}
ol.find li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 20px;padding:12px 0;border-top:1px solid var(--rule);align-items:baseline}
ol.find li:last-child{border-bottom:1px solid var(--rule)}
ol.find b{font-weight:600} ol.find span{color:var(--muted);font-size:14px;font-variant-numeric:tabular-nums;text-align:right}
@media (max-width:560px){ol.find li{grid-template-columns:1fr}ol.find span{text-align:left}}
.scroll{overflow-x:auto;border-radius:16px;background:var(--low);margin-top:10px}
table{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}
th,td{padding:7px 10px;text-align:right;white-space:nowrap}tr+tr td{border-top:1px solid var(--container)}
th{font-weight:600;color:var(--muted);font-size:12.5px}th:first-child,td:first-child,.l{text-align:left}
ul{margin:8px 0 0;padding-left:20px;display:flex;flex-direction:column;gap:6px;max-width:68ch;font-size:15px}
a{color:var(--primary)}details summary{cursor:pointer;font-weight:600}details{border-top:1px solid var(--rule);padding-top:12px}
[hidden]{display:none!important}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--surface);padding:8px 11px;border-radius:10px;font-size:12.5px;line-height:1.45;max-width:260px;z-index:20;font-variant-numeric:tabular-nums}
</style>
<div class="wrap">
<header><div class="kicker" id="kicker"></div><h1 id="title"></h1><p class="lede" id="lede"></p></header>
<section id="freeS"><h2 id="hF"></h2><div class="fig"><div class="legend" id="lgF"></div><svg id="cF" role="img" aria-label="Measured cost against share of runs that found the hidden checksum, one curve per method"></svg></div><p class="note" id="nF"></p></section>
<section><div class="row"><h2 id="hB"></h2><div class="seg" id="setting" role="group" aria-label="Model and effort"></div></div>
 <div class="fig"><div class="legend" id="lg"></div><svg id="cU" role="img" aria-label="Cost per task against outcome, one dot per method, with the restart curve"></svg></div><p class="note" id="nU"></p>
 <div class="tri" id="pB"></div><p class="note" id="nB"></p></section>
<section><h2 id="hA"></h2><div class="tri" id="pA"></div><p class="note" id="nA"></p></section>
<section><h2 id="hD"></h2><ol class="find" id="find"></ol></section>
<section style="gap:14px">
 <details><summary>Method and limits</summary><ul id="methods"></ul></details>
 <details><summary>Gain over a single agent, by task</summary><div class="scroll"><table id="heat"></table></div></details>
 <details><summary>Every configuration</summary><div class="scroll"><table id="all"></table></div></details>
 <p class="note" id="links"></p></section>
</div>
<div id="tip" hidden></div>
<script>
const D = __DATA__, F = D.F, $ = id => document.getElementById(id), NS = "http://www.w3.org/2000/svg";
const el = (t, a = {}, txt) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
const COL = {single: "var(--s-single)", plan: "var(--s-plan)", subagents: "var(--s-sub)", swarm: "var(--s-swarm)"};
const FAM = {single: "one agent: solid = restarted every 14 turns, dashed = one session, dotted = one session asked to keep going", plan: "idea tournament", subagents: "subagents", swarm: "swarm"};
const CVN = {relay: "restarts", open: "one session", "open-push": "one session, coached to keep going", "open-continue": "one session, told \"continue\"", "plan-open": "ideas, large", "plan-s-open": "ideas, small", "plan-tool-open": "ideas as tool", "plan2-s-open": "ideas v2, small", "plan2-l-open": "ideas v2, large",
 "plan2-tool-open": "ideas v2 as tool", "orch-open": "orchestrator", "sub-avail-open": "subagents optional", "sub-enc-open": "subagents encouraged", "swarm3-open": "swarm 3", "swarm6-open": "swarm 6", "swarm3-notalk-open": "swarm 3, no talk"};
const WALLK = /^(swarm|orch|sub-)/, cvS = a => ({f: famOf(a === "orch-open" ? "sub-orch" : a), dash: a === "open" ? "5 4" : a === "open-push" ? "1 5" : a === "open-continue" ? "8 3 1 3" : "", name: CVN[a] || a,
  step: q => a === "relay" ? q.s + " session" + (q.s > 1 ? "s" : "") : WALLK.test(a) ? Math.round(q.s * 2.5) + " min in" : "turn " + q.s});
const baseOf = a => a === "single" ? "open" : a.startsWith("restart") ? "relay" : a === "plan-l" ? "plan-open" : a === "sub-orch" ? "orch-open" : a + "-open";
const curvesOf = (g, t) => Object.keys((g && g.methods) || {}).map(a => ({a, pts: t ? (g.methods[a].per_task[t] || []) : g.methods[a].overall}));
const famOf = a => a.startsWith("plan") || a === "mix-plan" ? "plan" : a.startsWith("sub") || a === "mix-orch" ? "subagents" : (a.startsWith("swarm") || a.startsWith("iso") || ["lanes3","relay3x2","pull3"].includes(a)) ? "swarm" : "single";
const NAME = {"single":"single","restart3":"restart ×3","restart6":"restart ×6","restart12":"restart ×12","restart24":"restart ×24","long6":"one long session, 84 turns","long12":"one long session, 168 turns",
 "plan-s":"ideas, small","plan-l":"ideas, large","plan-tool":"ideas as tool","plan2-s":"ideas v2, small","plan2-l":"ideas v2, large","plan2-tool":"ideas v2 as tool",
 "sub-avail":"subagents optional","sub-enc":"subagents encouraged","sub-orch":"orchestrator","swarm3":"swarm 3","swarm6":"swarm 6","swarm3-notalk":"swarm 3, no talk",
 "iso3":"3 isolated + select","iso3-relay":"isolated + relay","iso3-lanes":"isolated, assigned bets","lanes3":"assigned lanes","relay3x2":"half-time restart","pull3":"pull-only board","mix-plan":"GLM plans","mix-orch":"GLM leads"};
const nm = a => NAME[a] || a, fmt$ = v => v == null ? "–" : v >= 1 ? "$" + v.toFixed(2) : v >= 0.1 ? "$" + v.toFixed(2) : "$" + v.toFixed(3), sg = v => v == null ? "–" : (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(2);
const tip = $("tip");
function showTip(ev, html) { tip.innerHTML = html; tip.hidden = false; const w = tip.offsetWidth, h = tip.offsetHeight; let x = ev.clientX + 14, y = ev.clientY + 14; if (x + w > innerWidth - 8) x = ev.clientX - w - 14; if (y + h > innerHeight - 8) y = ev.clientY - h - 14; tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px"; }
function hover(n, html) { n.addEventListener("mousemove", e => showTip(e, html)); n.addEventListener("mouseleave", () => { tip.hidden = true; }); n.addEventListener("click", e => showTip(e, html)); }
/* budget-free wave: measured cost (x, log) against share of runs that found the insight (y), one curve per method */
(function () {
  const T = (D.free || {}).logpress; if (!T || !T.points || !T.points.length) { $("freeS").style.display = "none"; return; }
  $("hF").innerHTML = F.hF || ""; $("nF").innerHTML = F.nF || "";
  const M = {single: ["one agent", COL.single, ""], continue: ["one agent + “Continue.”", COL.single, "5 4"], restart: ["fresh session after each “done”", COL.plan, ""], indep: ["independent agents, best kept", COL.swarm, ""], peers: ["peers with message board", COL.subagents, ""]};
  const key = m => m.startsWith("peers") ? "peers" : m;
  const P = T.points.filter(p => M[key(p.method)] && p.cost > 0).map(p => ({...p, g: key(p.method), N: p.method.startsWith("peers") && p.method.length > 5 ? +p.method.slice(5) : p.point}));
  $("lgF").innerHTML = Object.keys(M).filter(g => P.some(p => p.g === g)).map(g => `<span><i class="sw" style="background:${M[g][1]}${M[g][2] ? ";opacity:.5" : ""}"></i>${M[g][0]}</span>`).join("");
  const svg = $("cF"), W = 840, H = 420, L = 44, R = 150, T0 = 14, B = 40; svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = "";
  const lx = P.map(p => Math.log10(p.cost)), x0 = Math.min(...lx) - .08, x1 = Math.max(...lx) + .08;
  const X = v => L + (Math.log10(v) - x0) / (x1 - x0) * (W - L - R), Y = v => T0 + (1 - v) * (H - T0 - B);
  for (const t of [1, 2, 5, 10, 20]) if (Math.log10(t) > x0 && Math.log10(t) < x1) { svg.appendChild(el("line", {x1: X(t), x2: X(t), y1: T0, y2: H - B, stroke: "var(--container)"})); svg.appendChild(el("text", {x: X(t), y: H - B + 16, "text-anchor": "middle"}, "$" + t)); }
  for (const t of [0, .25, .5, .75, 1]) { svg.appendChild(el("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), stroke: "var(--container)"})); svg.appendChild(el("text", {x: L - 7, y: Y(t) + 4, "text-anchor": "end"}, Math.round(t * 100) + "%")); }
  svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle"}, "measured cost per run at list price (no budget was set)"));
  const ends = [];
  for (const g of Object.keys(M)) { const pts = P.filter(p => p.g === g).sort((a, b) => a.cost - b.cost); if (!pts.length) continue; const col = M[g][1];
    if (pts.length > 1) svg.appendChild(el("polyline", {points: pts.map(p => `${X(p.cost)},${Y(p.cracked_rate)}`).join(" "), fill: "none", stroke: col, "stroke-width": 2, "stroke-opacity": .75, ...(M[g][2] ? {"stroke-dasharray": M[g][2]} : {})}));
    for (const p of pts) { const x = X(p.cost), y = Y(p.cracked_rate);
      if (p.cracked_lo != null && p.cracked_hi != null) svg.appendChild(el("line", {x1: x, x2: x, y1: Y(p.cracked_hi), y2: Y(p.cracked_lo), stroke: col, "stroke-width": 1.5, "stroke-opacity": .3, "stroke-linecap": "round"}));
      svg.appendChild(el("circle", {cx: x, cy: y, r: 4.5, fill: col, stroke: "var(--low)", "stroke-width": 1.5}));
      const lab = g === "indep" ? `best of ${p.N}` : g === "peers" ? `${p.N} peers` : g === "restart" ? `${p.N} session${p.N > 1 ? "s" : ""}` : g === "continue" ? `${p.N} × “Continue.”` : "one agent";
      const h = el("circle", {cx: x, cy: y, r: 11, fill: "transparent"}); svg.appendChild(h);
      hover(h, `<b>${M[g][0]}</b> · ${lab}<br>found it: ${Math.round(p.cracked_rate * 100)}%${p.cracked_lo != null ? ` (${Math.round(p.cracked_lo * 100)}–${Math.round(p.cracked_hi * 100)}%)` : ""} · score ${p.score.toFixed(2)}× xz<br>$${p.cost.toFixed(2)} per run · ${Math.round(p.calls)} turns · n = ${p.n}${p.n_finished_runs < p.n ? ` (${p.n - p.n_finished_runs} still running)` : ""}`); }
    const e = pts[pts.length - 1]; ends.push([X(e.cost) + 10, Y(e.cracked_rate) + 4, g === "indep" ? "8 independent" : g === "peers" ? `${e.N} peers` : g === "restart" ? `restart ×${e.N}` : g === "continue" ? `“Continue.” ×${e.N}` : ""]); }
  ends.sort((a, b) => a[1] - b[1]); for (let i = 1; i < ends.length; i++) if (ends[i][1] - ends[i - 1][1] < 15) ends[i][1] = ends[i - 1][1] + 15;
  for (const [x, y, t] of ends) if (t) svg.appendChild(el("text", {x, y, class: "b"}, t));
  const one = P.find(p => p.g === "single"); if (one) svg.appendChild(el("text", {x: X(one.cost), y: Y(0) - 12, class: "b", "text-anchor": "middle"}, "one agent"));
})();
for (const k of ["kicker","title","lede","hA","nA","hB","nU","nB","hD","links"]) $(k).innerHTML = F[k] || "";
if (!F.hA) $("hA").parentElement.style.display = "none";
for (const [a, b] of F.find || []) { const li = document.createElement("li"); li.innerHTML = `<div>${a}</div><span>${b}</span>`; $("find").appendChild(li); }
for (const b of F.methods || []) { const li = document.createElement("li"); li.innerHTML = b; $("methods").appendChild(li); }
$("lg").innerHTML = Object.keys(FAM).map(f => `<span><i class="sw" style="background:${COL[f]}"></i>${FAM[f]}</span>`).join("");

/* one scatter used for every chart: x = cost per task (log), y = score; restart points joined as the reference line */
function scatter(id, pts, o = {}) {
  const svg = $(id); svg.innerHTML = ""; if (!pts.length) return;
  const W = o.W || 840, H = o.H || 460, L = 40, R = o.small ? 14 : 20, T = 12, B = 38; svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const CVS = (o.curves || []).filter(c => c.pts.length), cpts = CVS.flatMap(c => c.pts);
  const lx = pts.map(p => Math.log10(p.x)).concat(cpts.map(c => Math.log10(c.x))), x0 = Math.min(...lx) - .08, x1 = Math.max(...lx) + (o.small ? .12 : .3);
  const ally = pts.map(p => p.lo ?? p.y).concat(pts.map(p => p.hi ?? p.y), cpts.map(c => c.y)), y0 = o.y0 ?? Math.floor((Math.min(...ally) - .02) * 10) / 10, y1 = o.y1 ?? Math.ceil((Math.max(...ally) + .02) * 10) / 10;
  const X = v => L + (Math.log10(v) - x0) / (x1 - x0) * (W - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B), cl = v => Y(Math.max(y0, Math.min(y1, v)));
  for (const t of [.005, .01, .02, .05, .1, .2, .5, 1, 2, 5]) if (Math.log10(t) > x0 && Math.log10(t) < x1) { svg.appendChild(el("line", {x1: X(t), x2: X(t), y1: T, y2: H - B, stroke: "var(--container)"})); svg.appendChild(el("text", {x: X(t), y: H - B + 16, "text-anchor": "middle"}, fmt$(t))); }
  const st = o.step || .1;
  for (let t = Math.ceil(y0 / st - 1e-9) * st; t <= y1 + 1e-9; t += st) { svg.appendChild(el("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), stroke: "var(--container)"})); svg.appendChild(el("text", {x: L - 7, y: Y(t) + 4, "text-anchor": "end"}, t.toFixed(o.dec ?? 1))); }
  if (!o.small) svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle"}, o.ylabel || "cost per task at list price"));
  const boxes = [], ends = [], groups = [];
  /* Pareto set over every sampled point and every dot: nothing else is both cheaper and better */
  const every = CVS.flatMap(c => c.pts.map(q => [q.x, q.y])).concat(pts.map(p => [p.x, p.y])), par = q => !every.some(([x, y]) => (x <= q.x && y > q.y + 1e-9) || (x < q.x - 1e-12 && y >= q.y));
  for (const c of CVS) { const S = cvS(c.a), col = COL[S.f], g = el("g", {class: "cv", opacity: 1}); svg.appendChild(g); groups.push(g);
    const Bd = c.pts.filter(q => q.lo != null && q.hi != null), band = Bd.length > 1 && !o.small ? el("polygon", {points: Bd.map(q => `${X(q.x)},${cl(q.hi)}`).concat(Bd.slice().reverse().map(q => `${X(q.x)},${cl(q.lo)}`)).join(" "), fill: col, "fill-opacity": 0, stroke: "none"}) : null;
    if (band) g.appendChild(band);
    const line = el("polyline", {points: c.pts.map(q => `${X(q.x)},${cl(q.y)}`).join(" "), fill: "none", stroke: col, "stroke-opacity": .4, "stroke-width": o.small ? 1.5 : 2, "stroke-linejoin": "round", "stroke-linecap": "round", ...(S.dash ? {"stroke-dasharray": S.dash} : {})}); g.appendChild(line);
    const on = v => { line.setAttribute("stroke-opacity", v ? 1 : .4); line.setAttribute("stroke-width", v ? 3 : (o.small ? 1.5 : 2)); if (band) band.setAttribute("fill-opacity", v ? .14 : 0); for (const h of groups) if (h !== g) h.setAttribute("opacity", v ? .25 : 1); };
    let anyP = false;
    c.pts.forEach((q, i) => { const last = i === c.pts.length - 1, P = par(q); anyP = anyP || P;
      if (last) g.appendChild(el("circle", {cx: X(q.x), cy: cl(q.y), r: o.small ? 3 : 4.5, fill: "var(--low)", stroke: col, "stroke-width": 2}));
      else if (P) g.appendChild(el("circle", {cx: X(q.x), cy: cl(q.y), r: o.small ? 2.2 : 3, fill: col}));
      const h = el("circle", {cx: X(q.x), cy: cl(q.y), r: 7, fill: "transparent"}); g.appendChild(h); h.addEventListener("mouseenter", () => on(true)); h.addEventListener("mouseleave", () => on(false));
      hover(h, `<b>${S.name}</b> · ${S.step(q)}<br>${q.y.toFixed(o.dec ?? 2)}${q.lo != null && !o.small ? ` (${q.lo.toFixed(2)}–${q.hi.toFixed(2)})` : ""} · ${fmt$(q.x)} per task<br>mean of ${q.n} run${q.n > 1 ? "s" : ""}${q.live != null && q.live < q.n ? ` (${q.live} still going)` : ""} · ${Math.round(q.min)} min`); });
    const e = c.pts[c.pts.length - 1]; boxes.push([X(e.x) - 6, cl(e.y) - 6, X(e.x) + 6, cl(e.y) + 6]);
    if (o.lab ? o.lab.includes(c.a) : (anyP || ["relay", "open"].includes(c.a) || CVS.length <= 6)) ends.push([X(e.x) + 9, cl(e.y) + 4, S.name]); }
  if (!o.small) { ends.sort((a, b) => a[1] - b[1]); for (let i = 1; i < ends.length; i++) if (ends[i][1] - ends[i - 1][1] < 15) ends[i][1] = ends[i - 1][1] + 15;
    for (const [x, y, t] of ends) { svg.appendChild(el("text", {x, y, class: "b"}, t)); boxes.push([x, y - 11, x + t.length * 6.6, y + 3]); } }
  const hit = (b, c) => b[0] < c[2] && c[0] < b[2] && b[1] < c[3] && c[1] < b[3];
  for (const p of pts) boxes.push([X(p.x) - 7, Y(p.y) - 7, X(p.x) + 7, Y(p.y) + 7]);
  for (const p of pts) if (p.lo != null) svg.appendChild(el("line", {x1: X(p.x), x2: X(p.x), y1: Y(p.hi), y2: Y(p.lo), stroke: COL[famOf(p.a)], "stroke-width": 1.5, "stroke-opacity": .4, "stroke-linecap": "round"}));
  const order = [...pts].sort((a, b) => (b.a.startsWith("restart") || b.a === "single" || b.a === "sub-orch") - (a.a.startsWith("restart") || a.a === "single" || a.a === "sub-orch") || b.y - a.y);
  for (const p of order) { const x = X(p.x), y = Y(p.y), c = COL[famOf(p.a)], key = p.a === "single" || p.a.startsWith("restart");
    svg.appendChild(el("circle", {cx: x, cy: y, r: o.small ? 3.5 : 4.5, fill: c, "fill-opacity": .55, stroke: "var(--low)", "stroke-width": 1.5}));
    if (!o.small || o.label?.includes(p.a)) { const t = o.short ? ({restart3: "×3", restart6: "×6", restart12: "×12", iso3: "isolated + select"}[p.a] || nm(p.a)) : nm(p.a), w = t.length * 6.3 + 4;
      const cand = [[x + 10, y - 7, x + 10 + w, y + 7, "start", x + 10], [x - 10 - w, y - 7, x - 10, y + 7, "end", x - 10], [x - w / 2, y - 23, x + w / 2, y - 9, "middle", x], [x - w / 2, y + 9, x + w / 2, y + 23, "middle", x],
                    [x + 10, y - 19, x + 10 + w, y - 5, "start", x + 10], [x + 10, y + 5, x + 10 + w, y + 19, "start", x + 10]];
      const ok = cand.find(b => b[0] > L - 2 && b[2] < W - 2 && b[1] > T - 6 && !boxes.some(q => hit(b, q))) || cand[0];
      boxes.push(ok.slice(0, 4)); svg.appendChild(el("text", {x: ok[5], y: ok[1] + 11, "text-anchor": ok[4], class: "lab"}, t)); }
    const h = el("circle", {cx: x, cy: y, r: 13, fill: "transparent"}); svg.appendChild(h);
    hover(h, `<b>${nm(p.a)}</b><br>${p.y.toFixed(o.dec ?? 2)}${p.lo != null ? ` (${p.lo.toFixed(2)}–${p.hi.toFixed(2)})` : ""} · ${fmt$(p.x)} per task<br>${p.n} run${p.n > 1 ? "s" : ""}${p.min !== "–" ? " · " + p.min + " min" : ""}`); }
}
const UNIT = {heilbronn: ["heilbronn", "smallest triangle, × random-search reference", .5, 1], logpress: ["logpress", "compression, × better than xz", .5, 1], apfree: ["apfree", "set size, × greedy reference", .1, 1]};
const KEY = ["single", "restart3", "restart6", "restart12", "sub-orch", "iso3"];
for (const t of Object.keys(UNIT)) { const P = D.ptask[t] || []; if (!P.length) continue; const d = document.createElement("div"); d.className = "fig"; d.innerHTML = `<h3>${UNIT[t][0]} <span class="note" style="font-weight:400">· ${UNIT[t][1]}</span></h3><svg id="pA-${t}" role="img" aria-label="${t}: cost against result"></svg>`; $("pA").appendChild(d);
  const ys = P.map(p => p.y), s = UNIT[t][2], lo = Math.floor((Math.min(...ys) - s * .4) / s) * s, hi = Math.ceil((Math.max(...ys) + s * .4) / s) * s;
  const GP = D.curves.proto, Q = P.filter(p => !/^(restart|long|relay|open)/.test(p.a) && !/-open$/.test(p.a) && !(GP && GP.methods && GP.methods[baseOf(p.a)]));
  scatter("pA-" + t, Q.map(p => ({...p, lo: Math.max(lo, p.lo), hi: Math.min(hi, p.hi)})), {small: true, short: true, W: 320, H: 300, label: ["sub-orch", "iso3", "swarm3"], step: s, dec: UNIT[t][3], y0: lo, y1: hi, curves: curvesOf(D.curves.proto, t)}); }
/* all eight tasks in their own units + the judge, one run per dot; setting switch */
const TU = {lpack: "packed value / area", berth: "× better than greedy", polyharvest: "tournament Elo", alqblitz: "tournament Elo", apfree: "× greedy reference", heilbronn: "× random-search reference", zarank: "× greedy reference", logpress: "× better than xz"};
const SETTINGS = [["deepseek-v4.1-flash", "high", "DeepSeek high"], ["deepseek-v4.1-flash", "low", "DeepSeek low"], ["glm-5.3", "high", "GLM-5.3 high"], ["glm-5.3", "low", "GLM-5.3 low"]];
let setting = 0;
function nice(lo, hi) { const span = (hi - lo) || 1, raw = span / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), st = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= raw); return [st, Math.floor((lo - span * .08) / st) * st, Math.ceil((hi + span * .08) / st) * st, st >= 1 ? 0 : st >= .1 ? 1 : st >= .01 ? 2 : 3]; }
function drawB() {
  const host = $("pB"); host.innerHTML = ""; const [m, e] = SETTINGS[setting], C = D.cells.filter(c => c.m === m && c.e === e);
  const key = m + "|" + e, G = D.curves[key], SKIP = /^(restart|long|relay|open)|-open$/;
  const has = a => G && G.methods && G.methods[baseOf(a)];
  scatter("cU", ((D.curves.dots || {})[key] || []).filter(p => p.a === "single"), {curves: curvesOf(G), dec: 2, ylabel: `cost per task at list price · outcome: mean over ${G ? G.tasks.length : 8} tasks of the normal-fit score (0–1)`});
  const panels = Object.keys(TU).map(t => [t, TU[t], C.filter(c => c.t === t && !SKIP.test(c.a) && !(G && G.methods && G.methods[baseOf(c.a)] && (G.methods[baseOf(c.a)].per_task[t] || []).length)).map(c => ({a: c.a, x: c.x, y: c.u, n: 1, min: "–"})), curvesOf(G, t)]);
  const by = {}; for (const c of C) if (c.j != null) (by[c.a] ||= []).push(c);
  panels.push(["judge", "blind judge, mean of 8 tasks (0–1)", Object.entries(by).filter(([a, v]) => v.length >= 8).map(([a, v]) => ({a, x: v.reduce((s, c) => s + c.x, 0) / v.length, y: v.reduce((s, c) => s + c.j, 0) / v.length, n: v.length, min: "–"}))]);
  for (const [t, unit, P, cvt] of panels) { if (!P.length) continue; const d = document.createElement("div"); d.className = "fig"; d.innerHTML = `<h3>${t} <span class="note" style="font-weight:400">· ${unit}</span></h3><svg id="pB-${t}" role="img" aria-label="${t}: cost against result"></svg>`; host.appendChild(d);
    const ys = P.map(p => p.y).concat((cvt || []).flatMap(c => c.pts.slice(Math.min(2, c.pts.length - 1)).map(q => q.y))).sort((a, b) => a - b), q = ys[Math.floor(ys.length * .1)], [st, lo, hi, dec] = nice(Math.min(q, ys[Math.floor(ys.length / 2)]), ys[ys.length - 1]);
    scatter("pB-" + t, P.map(p => ({...p, y: Math.max(lo, p.y)})), {small: true, short: true, W: 320, H: 250, label: [], step: st, dec, y0: lo, y1: hi, curves: cvt || []}); }
}
SETTINGS.forEach((x, i) => { const b = document.createElement("button"); b.textContent = x[2]; b.id = "set-" + i; b.setAttribute("aria-pressed", i === setting); b.onclick = () => { setting = i; document.querySelectorAll("#setting button").forEach(y => y.setAttribute("aria-pressed", y === b)); drawB(); }; $("setting").appendChild(b); });
drawB();
const order = ["restart3","plan-s","plan-l","plan-tool","sub-avail","sub-enc","sub-orch","swarm3-notalk","swarm3","swarm6"].filter(a => D.effects[a]);
$("heat").innerHTML = `<tr><th class="l">method</th>` + D.tasks.map(x => `<th>${x}</th>`).join("") + `<th>all</th></tr>` + order.map(a => { const e = D.effects[a]; return `<tr><td class="l">${nm(a)}</td>` + D.tasks.map(x => { const v = e.by_task[x]; if (v == null) return "<td>–</td>";
  return `<td style="background:color-mix(in srgb, var(${v >= 0 ? "--pos" : "--neg"}) ${Math.round(Math.min(.6, Math.abs(v) * 1.3) * 100)}%, transparent)">${sg(v)}</td>`; }).join("") + `<td><b>${sg(e.pct)}</b></td></tr>`; }).join("");
$("all").innerHTML = `<tr><th class="l">model</th><th class="l">effort</th><th class="l">method</th><th>outcome (normal fit)</th><th>judge</th><th>Elo</th><th>cost</th><th>no cache</th><th>paid</th><th>turns</th><th>min</th><th>runs</th></tr>` +
  [...D.cfg].sort((a, b) => b.pct - a.pct).map(c => `<tr><td class="l">${c.m}</td><td class="l">${c.e}</td><td class="l">${nm(c.a)}</td><td>${c.pct.toFixed(2)}</td><td>${c.judge?.toFixed(2) ?? "–"}</td><td>${c.elo}</td><td>${fmt$(c.x)}</td><td>${fmt$(c.nocache)}</td><td>${fmt$(c.disc)}</td><td>${c.turns ?? "–"}</td><td>${c.min ?? "–"}</td><td>${c.n}</td></tr>`).join("");
</script>
"""
body = BODY.replace("__DATA__", json.dumps(DATA))
(ROOT / "results" / "report.html").write_text(body)
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "index.html").write_text('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                                          '<style>html{color-scheme:light dark}body{margin:0}</style>\n</head>\n<body>\n' + body + "\n</body>\n</html>\n")
print("wrote results/report.html and docs/index.html", len(body), "bytes")
