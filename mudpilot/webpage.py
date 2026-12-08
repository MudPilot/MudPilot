"""The phone page itself (served by webremote.py). Plain HTML/CSS/JS, no outside libraries, no inline
script or style (the page's Content-Security-Policy forbids both)."""

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#15171c">
<meta name="referrer" content="no-referrer">
<title>MudPilot</title>
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/icon.svg">
<link rel="stylesheet" href="/app.css">
</head>
<body>
<main id="pair" hidden>
  <h1>MudPilot</h1>
  <p>On the PC: Settings &rarr; Phone alerts &rarr; <b>Pair a phone</b>, then type the 6-digit code here.</p>
  <form id="pairform">
    <input id="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="123456">
    <button type="submit">Pair</button>
  </form>
  <p id="pairmsg" class="err"></p>
</main>
<main id="list" hidden>
  <header><h1>MudPilot</h1><span id="total" class="mut"></span></header>
  <p class="mut small">Pick a character.</p>
  <div id="cards"></div>
  <p id="listmsg" class="mut small"></p>
</main>
<main id="char" hidden>
  <header>
    <button id="back" class="icon" aria-label="All characters">&#8249;</button>
    <h1 id="cname"></h1>
    <span id="cpill" class="pill"></span>
    <button id="bchat" class="small chatbtn">Chat<span id="unread" hidden></span></button>
  </header>
  <div class="cols"><div class="left">
  <section id="cstats"></section>
  <section id="ctl" hidden>
    <div class="btns">
      <button id="bstop" class="big stop">Stop</button>
      <button id="bgoto">Go to</button><button id="brun">Run</button><button id="bsneak">Sneak</button>
      <button id="bloop">Loop</button>
    </div>
    <div class="seg" id="combat"><span class="mut small">Combat</span>
      <button data-m="fight">Fight</button><button data-m="sneak">Sneak by</button><button data-m="run">Run</button></div>
    <div class="chips" id="toggles"></div>
    <form id="typeform"><input id="typed" class="cmd" autocomplete="off" autocapitalize="off" spellcheck="false"
      maxlength="200" placeholder="Type a command"><button type="submit">Send</button></form>
    <div class="btns"><button id="bconn" class="small">Connect</button></div>
    <p id="toast" class="small mut"></p>
  </section>
  <p id="ctlwhy" class="mut small" hidden></p>
  <section id="cparty"></section>
  </div><div class="right">
  <div class="termbar"><span class="mut small">Screen</span>
    <span><button id="fminus" class="small">A&minus;</button><button id="fplus" class="small">A+</button></span></div>
  <pre id="term"></pre>
  </div></div>
  <p class="mut small foot">MudPilot keeps running on the PC whether this page is open or not.</p>
</main>
<main id="pick" hidden>
  <header>
    <button id="pback" class="icon" aria-label="Back">&#8249;</button>
    <h1 id="ptitle">Go to</h1>
  </header>
  <input id="pq" class="cmd" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Search, or 12/2085">
  <div id="plist"></div>
  <p id="pmsg" class="mut small"></p>
</main>
<div id="chatbox" hidden role="dialog" aria-label="Chat">
  <div class="chathead">
    <h2 id="chattitle">Chat</h2>
    <button id="chatclose" class="icon" aria-label="Close chat">&times;</button>
  </div>
  <div id="chatlist"></div>
  <form id="chatform">
    <select id="chatch" aria-label="Channel">
      <option>Gossip</option><option>Telepath</option><option>Say</option><option>Gangpath</option>
      <option>Broadcast</option><option>Auction</option>
    </select>
    <input id="chatto" class="cmd" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="20" placeholder="To (name)" hidden>
    <div class="row2"><input id="chatmsg" class="cmd" autocomplete="off" maxlength="180" placeholder="Message">
    <button type="submit">Send</button></div>
  </form>
  <p id="chatwhy" class="mut small" hidden></p>
</div>
<script src="/app.js"></script>
</body>
</html>
'''

CSS = r''':root{--bg:#15171c;--card:#1e2128;--line:#2c3039;--text:#e6e6e6;--mut:#9aa0aa;--ok:#5cb85c;
--warn:#e0a030;--bad:#e05050;--hp:#5cb85c;--ma:#4a90e2;--acc:#7aa7ff}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:12px 12px calc(16px + env(safe-area-inset-bottom))}
header{display:flex;align-items:center;gap:10px;margin:2px 0 10px}
h1{font-size:20px;font-weight:600;margin:0;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
button{background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 14px;font:inherit}
button:active{transform:scale(.97)}
button.icon{font-size:26px;line-height:1;padding:2px 12px 6px}
button.small,.small{font-size:12px}
button.small{padding:4px 10px;margin-left:6px}
input{background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:10px;font-size:22px;
letter-spacing:6px;width:9em;text-align:center}
form{display:flex;gap:10px;align-items:center;margin:16px 0}
.mut{color:var(--mut)}
.err{color:var(--bad)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:8px;cursor:pointer}
.card.off{opacity:.6}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.name{font-weight:600;font-size:16px}
.sub{color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar{height:6px;border-radius:3px;background:#2a2e36;overflow:hidden;margin-top:5px}
.bar i{display:block;height:100%;background:var(--hp)}
.bar.ma i{background:var(--ma)}
.bar.mid i{background:var(--warn)}
.bar.low i{background:var(--bad)}
.pill{font-size:12px;padding:2px 9px;border-radius:10px;background:#2a2e36;color:var(--mut);white-space:nowrap}
.pill.ok{background:#1f3a24;color:#8fd89a}
.pill.fight{background:#3d2f12;color:#f0c060}
.pill.bad{background:#3d1a1a;color:#f08a8a}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:8px 0}
.tile{background:var(--card);border-radius:10px;padding:6px 8px;min-width:0}
.tile .k{color:var(--mut);font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile .v{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile.wide{grid-column:1/-1}
.tile.wide .v{font-size:14px;font-weight:500;white-space:normal}
.hpline{display:flex;justify-content:space-between;font-size:13px;color:var(--mut);margin-top:8px}
#cparty .p{display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px solid var(--line)}
#cparty .p:first-of-type{border-top:0}
#cparty{background:var(--card);border-radius:10px;padding:6px 10px;margin-bottom:10px}
#cparty:empty{display:none}
.termbar{display:flex;justify-content:space-between;align-items:center;margin:6px 0 4px}
#term{background:#0b0c0f;color:#c8c8c8;border-radius:10px;padding:8px;margin:0;height:60vh;overflow-y:auto;
font:12px/1.35 ui-monospace,"Cascadia Mono",Consolas,"Roboto Mono",monospace;white-space:pre-wrap;word-break:break-word}
.c0{color:#7a7a7a}.c1{color:#c83c3c}.c2{color:#3cb43c}.c3{color:#c8a03c}.c4{color:#5a6ee6}.c5{color:#b450b4}
.c6{color:#3cb4b4}.c7{color:#c8c8c8}
.b.c0{color:#a0a0a0}.b.c1{color:#ff6464}.b.c2{color:#64ff64}.b.c3{color:#ffff64}.b.c4{color:#8296ff}
.b.c5{color:#ff78ff}.b.c6{color:#64ffff}.b.c7,.b.cx{color:#fff}
.foot{margin-top:10px}
#ctl{background:var(--card);border-radius:10px;padding:8px 10px;margin-bottom:10px}
.btns{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}
.btns button{flex:1 1 auto}
button.big{font-weight:600}
button.stop{background:#3d1a1a;border-color:#5a2a2a;color:#f6b0b0}
button.go{background:#1f3a24;border-color:#2f5a36;color:#a8e8b2}
button.on{background:#1f3a24;border-color:#2f5a36;color:#a8e8b2}
button.warnon{background:#3d2f12;border-color:#5a4520;color:#f0c060}
button:disabled{opacity:.45}
.seg{display:flex;align-items:center;gap:6px;margin:8px 0}
.seg button{flex:1;padding:6px 4px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.chips button{font-size:13px;padding:5px 10px}
input.cmd{font-size:16px;letter-spacing:0;text-align:left;width:100%;padding:9px}
#typeform{margin:8px 0}
#pick input.cmd{margin-bottom:8px}
.item{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:9px 12px;margin-bottom:6px;cursor:pointer}
.item .sub{white-space:normal}
#toast.err{color:var(--bad)}
/* a PC or tablet held sideways: the same page, laid out wide (phones keep the one column above) */
header .chatbtn{margin-left:0;position:relative;padding:6px 12px;font-size:14px}
#unread{position:absolute;top:-6px;right:-6px;background:var(--bad);color:#fff;border-radius:9px;font-size:11px;
min-width:18px;height:18px;line-height:18px;padding:0 4px;text-align:center}
#chatbox{position:fixed;inset:0;z-index:10;background:var(--bg);display:flex;flex-direction:column;
padding:10px 10px calc(10px + env(safe-area-inset-bottom))}
#chatbox[hidden]{display:none}
.chathead{display:flex;align-items:center;gap:8px}
.chathead h2{flex:1;font-size:18px;margin:0;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#chatlist{flex:1;overflow-y:auto;background:#0b0c0f;border-radius:10px;padding:8px;margin:8px 0;font-size:14px;line-height:1.4}
#chatlist .cl{padding:2px 0;word-break:break-word}
#chatlist .tm{color:#666;font-size:11px;margin-right:6px}
#chatlist .who{font-weight:600;margin-right:4px;cursor:pointer}
#chatlist .sep{color:var(--mut);font-size:12px;text-align:center;padding:4px 0}
.ch-gossip .who{color:#64d0ff}.ch-telepath .who{color:#ff8cff}.ch-say .who{color:#e6e6e6}
.ch-gangpath .who{color:#7cff7c}.ch-broadcast .who{color:#ffd060}.ch-auction .who{color:#ffb070}
.ch-yell .who{color:#ff7070}.ch-realm,.ch-action{color:var(--mut)}
#chatform{display:flex;gap:6px;margin:0;flex-wrap:wrap}
#chatform select{background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 4px;font:inherit;flex:0 0 auto}
#chatform #chatmsg{flex:1 1 0;min-width:0;width:auto}
#chatform #chatto{flex:1 1 0;min-width:0;width:auto}
#chatform .row2{display:flex;gap:6px;flex:1 1 100%}
@media (min-width:900px){
  #chatbox{inset:auto 20px 20px auto;width:520px;height:min(640px,75vh);border:1px solid var(--line);border-radius:14px;
  background:var(--card);box-shadow:0 10px 40px rgba(0,0,0,.55)}
  #chatform select,#chatform input{background:var(--bg)}
  main{max-width:1500px;padding:16px 20px}
  h1{font-size:22px}
  #cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:10px}
  #cards .card{margin:0}
  .cols{display:grid;grid-template-columns:minmax(380px,460px) 1fr;gap:18px;align-items:start}
  .right{position:sticky;top:12px}
  #term{height:calc(100vh - 120px);min-height:420px;font-size:13px}
  #plist{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:6px}
  #plist .item{margin:0}
  #pick input.cmd{max-width:520px}
  button:hover{border-color:#4a5262}
  .card:hover,.item:hover{border-color:#4a5262}
}
@media (min-width:1400px){
  .cols{grid-template-columns:480px 1fr}
}
'''

JS = r'''"use strict";
let view = "list";
let KEY = "";
let PEER = "";            // another MudPilot on the PC (its data folder): this page passes its requests on
try { KEY = localStorage.getItem("mpkey") || ""; } catch (e) {}
(function takeHash() {
  const h = location.hash || "";
  const k = h.match(/k=([A-Za-z0-9_-]+)/);
  if (k) { KEY = k[1]; try { localStorage.setItem("mpkey", KEY); } catch (e) {} }
  const v = h.match(/v=(\w+)/);
  if (v) view = v[1];
  if (h) history.replaceState(null, "", location.pathname);
})();

const $ = (id) => document.getElementById(id);
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text;
  return e;
}
function fmt(n) {
  n = Number(n) || 0;
  if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
  if (n >= 1e3) return Math.round(n / 1e3) + "k";
  return String(Math.round(n));
}
function dur(s) {
  s = Math.max(0, Math.round(Number(s) || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? h + "h " + m + "m" : m + "m";
}
function pct(a, b, p) {
  if (p !== undefined && p !== null) return Math.max(0, Math.min(100, Number(p)));
  return b ? Math.max(0, Math.min(100, 100 * a / b)) : null;
}
function bar(p, ma) {
  const b = el("div", "bar" + (ma ? " ma" : "") + (!ma && p !== null && p < 35 ? " low" : !ma && p !== null && p < 65 ? " mid" : ""));
  const i = el("i");
  i.style.width = (p === null ? 0 : p) + "%";
  b.appendChild(i);
  return b;
}
function pill(d) {
  if (!d.connected) return ["disconnected", "bad"];
  if (!d.in_game) return ["at the menu", "bad"];
  if (d.in_combat) return ["fighting", "fight"];
  if (d.walking) return ["walking", "ok"];
  return ["idle", ""];
}

async function api(path, opts) {
  const o = Object.assign({ cache: "no-store" }, opts || {});
  o.headers = Object.assign({ "X-MudPilot-Key": KEY }, PEER && path !== "/api/peers" ? { "X-MudPilot-Peer": PEER } : {}, o.headers || {});
  const r = await fetch(path, o);
  if (r.status === 403 && path !== "/api/pair") { show("pair"); throw new Error("not paired"); }
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json();
}

function show(v) {
  view = v;
  if (v !== "char") closeChat();
  for (const id of ["pair", "list", "char", "pick"]) $(id).hidden = id !== v;
  if (v === "list") pollList(true);
  if (v === "char") { pollMe(true); pollScreen(true); pollChat(true); }
}

// ---------------------------------------------------------------- pairing
$("pairform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const code = $("code").value.trim();
  if (!/^\d{6}$/.test(code)) { $("pairmsg").textContent = "Type the 6 digits MudPilot shows."; return; }
  $("pairmsg").textContent = "";
  try {
    const r = await fetch("/api/pair", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) });
    if (!r.ok) { $("pairmsg").textContent = "That code didn't work (wrong, used up or over 5 minutes old)."; return; }
    KEY = (await r.json()).key || "";
    try { localStorage.setItem("mpkey", KEY); } catch (e) {}
    $("code").value = "";
    show("list");
  } catch (e) { $("pairmsg").textContent = "Couldn't reach MudPilot."; }
});
$("code").addEventListener("input", () => { $("pairmsg").textContent = ""; });

// ---------------------------------------------------------------- all characters
let listT = 0;
async function pollList(now) {
  clearTimeout(listT);
  if (view !== "list") return;
  if (!document.hidden || now) {
    try { renderList((await api("/api/peers")).peers || []); $("listmsg").textContent = ""; }
    catch (e) { if (view === "list") $("listmsg").textContent = "Can't reach MudPilot on the PC right now — retrying."; }
  }
  listT = setTimeout(pollList, 3000);
}
let lastList = "";
function renderList(peers) {
  const sig = JSON.stringify(peers.map((p) => [p.folder, p.name, p.fresh, p.connected, p.in_game, p.in_combat,
    p.walking, p.exp_hr, p.room_name, p.status, p.leader, p.hp, p.max_hp, p.ma, p.max_ma, p.hp_pct, p.ma_pct, p.port]));
  if (sig === lastList && $("cards").childElementCount) return;    // unchanged: don't redraw under your finger
  lastList = sig;
  const box = $("cards");
  box.replaceChildren();
  let total = 0, on = 0;
  for (const p of peers) {
    const live = p.fresh && p.connected;
    if (live) { total += Number(p.exp_hr) || 0; on++; }
    const c = el("div", "card" + (live ? "" : " off"));
    const r1 = el("div", "row");
    r1.appendChild(el("span", "name", p.name || p.folder));
    const [pt, pc] = p.fresh ? pill(p) : ["closed", "bad"];
    const right = el("span", "pill " + pc, live && p.exp_hr ? fmt(p.exp_hr) + "/hr" : pt);
    r1.appendChild(right);
    c.appendChild(r1);
    const where = p.room_name || (p.room ? "room " + p.room.join("/") : "");
    const who = p.leader ? "follows " + p.leader : (p.party && p.party.length ? "leads " + p.party.length : "");
    c.appendChild(el("div", "sub", [where, who].filter(Boolean).join(" · ") || p.folder));
    c.appendChild(el("div", "sub", p.fresh ? (p.status || "") : "not running (last seen " + dur(p.age) + " ago)"));
    if (live) {
      c.appendChild(bar(pct(p.hp, p.max_hp, p.hp_pct), false));
      c.appendChild(bar(pct(p.ma, p.max_ma, p.ma_pct), true));
    }
    c.addEventListener("click", () => openPeer(p));
    box.appendChild(c);
  }
  $("total").textContent = on ? on + " on · " + fmt(total) + "/hr" : "";
}
function openPeer(p) {
  if (!p.me && !p.port) { $("listmsg").textContent = (p.name || p.folder) + ": its phone page isn't on (tick it in that MudPilot's Settings)."; return; }
  PEER = p.me ? "" : p.folder;
  ME = {};
  $("term").replaceChildren(); seq = 0; partialEl = null;
  resetChat();
  $("cname").textContent = p.name || p.folder;
  $("toast").textContent = "";
  show("char");
}

// ---------------------------------------------------------------- one character
let meT = 0;
async function pollMe(now) {
  clearTimeout(meT);
  if (view !== "char") return;
  if (!document.hidden || now) {
    try { renderMe(await api("/api/me")); } catch (e) {}
  }
  meT = setTimeout(pollMe, 2000);
}
function tile(k, v, wide) {
  const t = el("div", "tile" + (wide ? " wide" : ""));
  t.appendChild(el("div", "k", k));
  t.appendChild(el("div", "v", v));
  return t;
}
function renderMe(d) {
  if (!d || !d.t) return;
  $("cname").textContent = d.name || "MudPilot";
  document.title = (d.name || "MudPilot") + " — MudPilot";
  const [pt, pc] = pill(d);
  $("cpill").textContent = pt;
  $("cpill").className = "pill " + pc;
  const s = $("cstats");
  s.replaceChildren();
  const hp = el("div", "hpline");
  hp.appendChild(el("span", "", "HP " + (d.hp || 0) + "/" + (d.max_hp || 0)));
  hp.appendChild(el("span", "", "MA " + (d.ma || 0) + "/" + (d.max_ma || 0)));
  s.appendChild(hp);
  s.appendChild(bar(pct(d.hp, d.max_hp), false));
  s.appendChild(bar(pct(d.ma, d.max_ma), true));
  const g = el("div", "grid");
  g.appendChild(tile("Exp/hr", fmt(d.exp_hr)));
  g.appendChild(tile("Last 30 min", fmt(d.exp_hr_30) + "/hr"));
  g.appendChild(tile("Exp made", fmt(d.exp_session)));
  g.appendChild(tile("Session", dur(d.session_secs)));
  g.appendChild(tile("Level", d.level ? String(d.level) : "?"));
  g.appendChild(tile("Next level", d.exp_needed ? fmt(d.exp_needed) : "?"));
  const where = (d.room_name || "") + (d.room ? " (" + d.room.join("/") + ")" : "");
  const doing = (d.path ? (d.loop ? "Looping " : "Walking ") + d.path + (d.loop && d.laps ? ", lap " + d.laps : "") + " — " : "") + (d.status || "");
  g.appendChild(tile(where || "Room unknown", doing || "Nothing", true));
  s.appendChild(g);
  renderCtl(d);
  const p = $("cparty");
  p.replaceChildren();
  if (d.leader) p.appendChild(el("div", "p", "Following " + d.leader));
  for (const m of d.party || []) {
    const r = el("div", "p");
    r.appendChild(el("span", "", m.name + (m.class ? " (" + m.class + ")" : "")));
    r.appendChild(el("span", "mut", "HP " + (m.hp ?? "?") + "% · MA " + (m.ma ?? "?") + "%"));
    p.appendChild(r);
  }
}

let seq = 0, scrT = 0, partialEl = null;
const MAXLINES = 400;
async function pollScreen(now) {
  clearTimeout(scrT);
  if (view !== "char") return;
  if (!document.hidden || now) {
    try { addScreen(await api("/api/screen?since=" + (now ? 0 : seq))); } catch (e) {}
  }
  scrT = setTimeout(pollScreen, 1000);
}
function lineEl(segs) {
  const d = el("div");
  for (const [t, fg, b] of segs) {
    const sp = el("span", "c" + (fg === null || fg === undefined ? "x" : fg) + (b ? " b" : ""), t);
    d.appendChild(sp);
  }
  if (!segs.length) d.textContent = " ";
  return d;
}
function addScreen(r) {
  const t = $("term");
  const atEnd = t.scrollHeight - t.scrollTop - t.clientHeight < 40;
  if (r.reset) { t.replaceChildren(); partialEl = null; }
  if (partialEl) { partialEl.remove(); partialEl = null; }
  for (const segs of r.lines || []) t.appendChild(lineEl(segs));
  while (t.childElementCount > MAXLINES) t.firstChild.remove();
  if (r.partial) { partialEl = el("div", "cx", r.partial); t.appendChild(partialEl); }
  seq = r.seq || 0;
  if (atEnd || r.reset) t.scrollTop = t.scrollHeight;
}

// ---------------------------------------------------------------- controls (web_control)
const TOGGLES = [["no_wait", "NoWait", 1], ["hands_off", "Hands off", 1], ["no_hang", "NoHang", 1],
  ["auto_rest", "Rest"], ["auto_nuke", "Nuke"], ["auto_heal", "Heal"], ["auto_bless", "Bless"],
  ["auto_loot", "Get"], ["loot_cash", "Cash"], ["eco_travel", "Eco"], ["auto_sneak", "Sneak step"]];
let ME = {};
function toast(m, bad) { const t = $("toast"); t.textContent = m || ""; t.className = "small " + (bad ? "err" : "mut"); }
async function act(a, v) {
  toast("…");
  try {
    const r = await api("/api/do", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ a: a, v: v || "" }) });
    toast(r.msg || (r.ok ? "done" : "didn't work"), !r.ok);
    setTimeout(() => pollMe(true), 400);
    return r.ok;
  } catch (e) { toast("Couldn't reach MudPilot.", true); return false; }
}
function renderCtl(d) {
  ME = d;
  $("chattitle").textContent = "Chat — " + (d.name || "MudPilot");
  $("chatform").hidden = !d.control;
  $("chatwhy").hidden = !!d.control;
  $("chatwhy").textContent = d.control ? "" : (d.control_why || "Watch-only.") + " Reading works; sending needs control.";
  $("ctl").hidden = !d.control;
  $("ctlwhy").hidden = !!d.control;
  $("ctlwhy").textContent = d.control ? "" : (d.control_why || "Watch-only.");
  if (!d.control) return;
  const b = $("bstop");
  if (d.walking || d.planning) { b.textContent = "Stop"; b.className = "big stop"; b.disabled = false; }
  else if (d.resume) { b.textContent = "Rego"; b.className = "big go"; b.disabled = false; }
  else { b.textContent = "Stopped"; b.className = "big"; b.disabled = true; }
  for (const x of $("combat").querySelectorAll("button")) x.className = x.dataset.m === d.combat ? "on" : "";
  const box = $("toggles");
  if (!box.childElementCount) {
    for (const [k, label, warn] of TOGGLES) {
      const x = el("button", "", label);
      x.dataset.k = k; x.dataset.w = warn ? "1" : "";
      x.addEventListener("click", () => act("toggle", k));
      box.appendChild(x);
    }
  }
  for (const x of box.querySelectorAll("button")) {
    const k = x.dataset.k, tg = d.toggles || {};
    x.hidden = !(k in tg);
    x.className = tg[k] ? (x.dataset.w ? "warnon" : "on") : "";
  }
  const c = $("bconn");
  c.textContent = d.connected ? "Hang up" : "Connect";
  c.className = "small " + (d.connected ? "stop" : "go");
}
$("bstop").addEventListener("click", () => act(ME.walking || ME.planning ? "stop" : "rego"));
$("bconn").addEventListener("click", () => {
  if (ME.connected) { if (confirm("Hang up " + (ME.name || "this character") + "? It stays offline until you Connect.")) act("hangup"); }
  else act("connect");
});
for (const x of $("combat").querySelectorAll("button")) x.addEventListener("click", () => act("combat", x.dataset.m));
$("typeform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const t = $("typed").value.trim();
  if (!t) return;
  if (await act("type", t)) $("typed").value = "";
});

let pickMode = "goto", pickT = 0;
const PICK_TITLES = { goto: "Go to", run: "Run to", sneak: "Sneak to", loop: "Start a loop" };
function openPick(m) {
  pickMode = m;
  $("ptitle").textContent = PICK_TITLES[m];
  $("pq").value = "";
  $("plist").replaceChildren();
  $("pmsg").textContent = "Loading…";
  show("pick");
  loadPick();
}
async function loadPick() {
  try {
    const r = await api("/api/places?q=" + encodeURIComponent($("pq").value.trim()));
    renderPick(r);
  } catch (e) { $("pmsg").textContent = "Couldn't reach MudPilot."; }
}
function renderPick(r) {
  const box = $("plist");
  box.replaceChildren();
  $("pmsg").textContent = r.error || "";
  if (pickMode === "loop") {
    for (const l of r.loops || []) {
      const it = el("div", "item", l);
      it.addEventListener("click", async () => { if (await act("loop", l)) show("char"); });
      box.appendChild(it);
    }
    if (!(r.loops || []).length && !r.error) $("pmsg").textContent = "No loops match.";
    return;
  }
  for (const x of r.rooms || []) {
    const it = el("div", "item");
    it.appendChild(el("div", "", x.n));
    it.appendChild(el("div", "sub", x.k + (x.a ? " · " + x.a : "")));
    it.addEventListener("click", async () => { if (await act(pickMode, x.k)) show("char"); });
    box.appendChild(it);
  }
  if (!(r.rooms || []).length && !r.error) $("pmsg").textContent = "No rooms match. Try a room number like 12/2085.";
}
$("pq").addEventListener("input", () => { clearTimeout(pickT); pickT = setTimeout(loadPick, 350); });
$("pback").addEventListener("click", () => show("char"));
$("bgoto").addEventListener("click", () => openPick("goto"));
$("brun").addEventListener("click", () => openPick("run"));
$("bsneak").addEventListener("click", () => openPick("sneak"));
$("bloop").addEventListener("click", () => openPick("loop"));

// ---------------------------------------------------------------- chat box
let chatSince = 0, chatT = 0, chatOpen = false, unread = 0, chatFirst = true;
const CHATMAX = 400;
function resetChat() { chatSince = 0; unread = 0; chatFirst = true; $("chatlist").replaceChildren(); badge(); }
function badge() {
  const u = $("unread");
  u.hidden = !unread;
  u.textContent = unread > 99 ? "99+" : String(unread);
}
async function pollChat(now) {
  clearTimeout(chatT);
  if (view !== "char") return;
  if (!document.hidden || now) {
    try { addChat(await api("/api/chat?since=" + chatSince)); } catch (e) {}
  }
  chatT = setTimeout(pollChat, chatOpen ? 1500 : 3000);
}
function hhmm(t) {
  const d = new Date(t * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
function addChat(r) {
  const box = $("chatlist");
  const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  let fresh = 0;
  for (const [t, ch, who, msg] of r.lines || []) {
    if (t <= chatSince) continue;
    chatSince = t;
    if (ch === "restart") { box.appendChild(el("div", "sep", msg)); continue; }
    const base = ch.split("-")[0];
    const line = el("div", "cl ch-" + base);
    line.appendChild(el("span", "tm", hhmm(t)));
    if (base === "realm") line.appendChild(document.createTextNode(who + " " + msg));
    else if (base === "action") line.appendChild(document.createTextNode(msg));
    else {
      const w = el("span", "who", (base === "telepath" && !who.startsWith("You") ? who + " (tele)" : who) +
        (base === "gossip" ? " gossips:" : base === "gangpath" ? " gangpaths:" : base === "auction" ? " auctions:" :
         base === "broadcast" ? " broadcasts:" : base === "yell" ? " yells:" : ":"));
      const name = (who.match(/^You → (\w+)/) || who.match(/^(\w+)/) || [])[1];
      if (name && name !== "You") w.addEventListener("click", () => replyTo(name));
      line.appendChild(w);
      line.appendChild(document.createTextNode(msg));
      if (!who.startsWith("You")) fresh++;
    }
    box.appendChild(line);
  }
  while (box.childElementCount > CHATMAX) box.firstChild.remove();
  if (!chatOpen && !chatFirst) { unread += fresh; badge(); }
  chatFirst = false;
  if (atEnd || r.reset) box.scrollTop = box.scrollHeight;
}
function chanUI() {
  const tp = $("chatch").value === "Telepath";
  $("chatto").hidden = !tp;
  try { localStorage.setItem("mpchan", $("chatch").value); } catch (e) {}
}
function replyTo(name) {
  $("chatch").value = "Telepath";
  $("chatto").value = name;
  chanUI();
  $("chatmsg").focus();
}
function openChat() {
  chatOpen = true; unread = 0; badge();
  $("chatbox").hidden = false;
  const box = $("chatlist");
  box.scrollTop = box.scrollHeight;
  pollChat(true);
  if (WIDE) $("chatmsg").focus();
}
function closeChat() { chatOpen = false; $("chatbox").hidden = true; }
try { const c = localStorage.getItem("mpchan"); if (c) $("chatch").value = c; } catch (e) {}
if (!$("chatch").value) $("chatch").value = "Gossip";
chanUI();
$("chatch").addEventListener("change", chanUI);
$("bchat").addEventListener("click", () => (chatOpen ? closeChat() : openChat()));
$("chatclose").addEventListener("click", closeChat);
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && chatOpen) closeChat(); });
$("chatform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = $("chatmsg").value.trim();
  if (!msg) return;
  const ch = $("chatch").value, to = $("chatto").value.trim();
  if (ch === "Telepath" && !to) { toast("Who to? Type a name.", true); $("chatto").focus(); return; }
  const ok = await act("chat", JSON.stringify({ ch: ch, to: to, msg: msg }));
  if (ok) { $("chatmsg").value = ""; setTimeout(() => pollChat(true), 500); }
  else $("chatwhy").hidden = false, $("chatwhy").textContent = $("toast").textContent;
});

const WIDE = window.matchMedia("(min-width: 900px)").matches;
let fsize = WIDE ? 14 : 12;
try { fsize = Number(localStorage.getItem(WIDE ? "mpfontw" : "mpfont")) || fsize; } catch (e) {}
function setFont(n) {
  fsize = Math.max(8, Math.min(20, n));
  $("term").style.fontSize = fsize + "px";
  try { localStorage.setItem(WIDE ? "mpfontw" : "mpfont", String(fsize)); } catch (e) {}
}
setFont(fsize);
$("fminus").addEventListener("click", () => setFont(fsize - 1));
$("fplus").addEventListener("click", () => setFont(fsize + 1));
$("back").addEventListener("click", () => { PEER = ""; show("list"); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && view !== "pick") show(view); });

show(KEY ? (view === "char" ? "char" : "list") : "pair");
'''

MANIFEST = r'''{"name":"MudPilot","short_name":"MudPilot","start_url":"/","display":"standalone",
"background_color":"#15171c","theme_color":"#15171c",
"icons":[{"src":"/icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any"}]}
'''

ICON = r'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><rect width="96" height="96" rx="20" fill="#15171c"/>
<path d="M18 70V28l15 22 15-22 15 22 15-22v42" fill="none" stroke="#7aa7ff" stroke-width="8" stroke-linecap="round"
stroke-linejoin="round"/></svg>
'''

FILES = {
    "/": (HTML, "text/html; charset=utf-8"),
    "/index.html": (HTML, "text/html; charset=utf-8"),
    "/app.css": (CSS, "text/css; charset=utf-8"),
    "/app.js": (JS, "text/javascript; charset=utf-8"),
    "/manifest.json": (MANIFEST, "application/manifest+json"),
    "/icon.svg": (ICON, "image/svg+xml"),
}
