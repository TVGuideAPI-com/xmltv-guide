"""The page the guide server shows, in one piece, so that it needs nothing from anywhere else."""

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TV guide at home</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect x='2' y='5' width='28' height='19' rx='4' fill='%231f5f8b'/%3E%3Cpath d='M7 11h9M7 15h14M7 19h6' stroke='%23fff' stroke-width='2' stroke-linecap='round'/%3E%3Cpath d='M11 28h10' stroke='%231f5f8b' stroke-width='2.5' stroke-linecap='round'/%3E%3C/svg%3E">
<style>
:root { --ink: #1c2b3a; --soft: #5b6b7b; --line: #dde5ec; --page: #f3f6f9; --card: #fff; --blue: #1f5f8b; --pale: #e8f0f7; --warn: #8a5a00; --warnpale: #fdf4e0; --good: #2d7a55; }
@media (prefers-color-scheme: dark) { :root { --ink: #e6edf3; --soft: #9aabbb; --line: #2b3946; --page: #111920; --card: #192430; --blue: #6fb1dd; --pale: #22323f; --warn: #e4b75a; --warnpale: #33290f; --good: #6cc79b; } }
* { box-sizing: border-box; margin: 0; }
body { font: 15px/1.5 Calibri, Roboto, "Segoe UI", Arial, sans-serif; color: var(--ink); background: var(--page); }
header { background: var(--card); border-bottom: 1px solid var(--line); }
.in { max-width: 1240px; margin: 0 auto; padding: 0 20px; }
header .in { display: flex; align-items: center; gap: 14px; min-height: 64px; }
h1 { font-size: 19px; font-weight: 400; }
h2 { font-size: 16px; font-weight: 400; }
.state { color: var(--soft); font-size: 14px; flex: 1; }
button { font: inherit; font-size: 14px; width: 104px; height: 34px; white-space: nowrap; border: 1px solid var(--line); border-radius: 10px; background: var(--card); color: var(--ink); cursor: pointer; }
button:hover { border-color: var(--blue); color: var(--blue); }
button.main { background: var(--blue); border-color: var(--blue); color: var(--card); }
button.main:hover { opacity: .9; }
button:disabled { opacity: .5; cursor: default; }
:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
main { padding: 20px 0 40px; display: grid; gap: 20px; }
.note { background: var(--warnpale); color: var(--warn); border-radius: 10px; padding: 11px 16px; }
.note a { color: inherit; }
.facts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; }
.fact { padding: 13px 16px; }
.fact span { display: block; color: var(--soft); font-size: 13px; }
.fact output { font-size: 21px; font-variant-numeric: tabular-nums; }
.two { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); gap: 20px; align-items: start; }
.stack { display: grid; gap: 20px; }
.head { padding: 14px 16px; border-bottom: 1px solid var(--line); display: flex; justify-content: space-between; gap: 12px; color: var(--soft); font-size: 14px; }
.head h2 { color: var(--ink); }
form { display: grid; grid-template-columns: 1fr 72px 104px; gap: 10px; padding: 14px 16px; }
input { font: inherit; color: inherit; width: 100%; height: 34px; padding: 0 11px; border: 1px solid var(--line); border-radius: 10px; background: var(--page); }
.row { display: grid; grid-template-columns: 34px minmax(0, 1fr) minmax(0, 1.3fr) 104px; gap: 12px; align-items: center; padding: 9px 16px; border-top: 1px solid var(--line); min-height: 56px; }
.head + div > .row:first-child, .head + div > .empty:first-child { border-top: 0; }
.row:hover { background: var(--pale); }
.row.plain { grid-template-columns: minmax(0, 1fr) 104px; }
.logo { width: 34px; height: 24px; object-fit: contain; border-radius: 4px; background: #fff; }
.none { width: 34px; height: 24px; border-radius: 4px; background: var(--pale); color: var(--blue); font-size: 12px; display: grid; place-items: center; }
.cut { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
small { color: var(--soft); font-size: 13px; }
.bar { height: 3px; border-radius: 3px; background: var(--line); margin-top: 4px; overflow: hidden; }
.bar i { display: block; height: 100%; background: var(--blue); transition: width 1s linear; }
.empty { padding: 22px 16px; color: var(--soft); border-top: 1px solid var(--line); }
details { border-top: 1px solid var(--line); }
details:first-of-type { border-top: 0; }
summary { cursor: pointer; padding: 11px 16px; list-style: none; display: flex; justify-content: space-between; }
summary::-webkit-details-marker { display: none; }
summary::after { content: "+"; color: var(--soft); }
details[open] summary::after { content: "\2212"; }
summary:hover { color: var(--blue); }
.steps { padding: 0 16px 14px; }
.steps ol { padding-left: 19px; margin-bottom: 10px; }
.copy { display: grid; grid-template-columns: minmax(0, 1fr) 104px; gap: 10px; }
pre { font: 13px/1.5 Consolas, Menlo, monospace; background: var(--page); border: 1px solid var(--line); border-radius: 10px; padding: 6px 11px; overflow-x: auto; min-height: 34px; }
.maybe { display: flex; flex-wrap: wrap; gap: 8px; padding: 0 16px 12px; }
.maybe button { width: 190px; overflow: hidden; text-overflow: ellipsis; padding: 0 10px; }
@media (max-width: 860px) { .two { grid-template-columns: minmax(0, 1fr); } .facts { grid-template-columns: 1fr 1fr; gap: 12px; } }
@media (max-width: 560px) { .row { grid-template-columns: 34px minmax(0, 1fr) 104px; } .row .on { grid-column: 2 / 4; grid-row: 2; } .state { display: none; } h1 { flex: 1; } }
</style>
</head>
<body>
<header><div class="in"><h1>TV guide at home</h1><p class="state" id="state" role="status">Looking</p><button class="main" id="again">Refresh</button></div></header>
<div class="in"><main>
<p class="note" id="note" hidden></p>
<section class="facts">
<div class="card fact"><span>Channels</span><output id="n">-</output></div>
<div class="card fact"><span>Programmes</span><output id="p">-</output></div>
<div class="card fact"><span>Guide runs to</span><output id="to">-</output></div>
<div class="card fact"><span>API calls left</span><output id="left">-</output></div>
</section>
<div class="two">
<div class="stack">
<section class="card">
<div class="head"><h2>Add a channel</h2></div>
<form id="find"><input id="q" placeholder="Name of a channel" aria-label="Name of a channel" autocomplete="off"><input id="country" placeholder="GB" maxlength="2" aria-label="Country, two letters"><button>Search</button></form>
<div id="found"></div>
</section>
<section class="card" id="openbox" hidden>
<div class="head"><h2>Not found in the guide</h2><span>From the playlist</span></div>
<div id="open"></div>
</section>
<section class="card">
<div class="head"><h2>Channels in the guide</h2><span>On now</span></div>
<div id="list"></div>
</section>
</div>
<section class="card" id="players"><div class="head"><h2>Connect a player</h2></div></section>
</div>
</main></div>
<script>
const $ = id => document.getElementById(id), here = location.origin;
const make = (tag, set = {}, ...inside) => { const e = Object.assign(document.createElement(tag), set); e.append(...inside); return e; };
const clock = t => new Date(t).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
const day = t => new Date(t).toLocaleDateString([], {weekday: "short", day: "numeric", month: "short"});
let state = null, soon = null;

const PLAYERS = [
  ["Kodi", ["Settings, Add-ons, PVR IPTV Simple Client, Configure.", "Under EPG choose Remote path, and paste this address."], "/guide.xml"],
  ["Jellyfin", ["Dashboard, Live TV, add a TV guide data provider, XMLTV.", "Paste this address, save, and refresh the guide data."], "/guide.xml"],
  ["Emby", ["Manage server, Live TV, TV guide data, add XMLTV.", "Paste this address and save."], "/guide.xml"],
  ["Plex", ["Set up the DVR, and choose to use an XMLTV guide.", "Paste this address, and match the channels by name."], "/guide.xml"],
  ["TVheadend", ["Configuration, Channel / EPG, EPG Grabber Modules.", "Turn on the XMLTV URL grabber, and paste this address there. It comes with version 4.3."], "/guide.xml"],
  ["Home Assistant", ["Add this to configuration.yaml, with the name of a channel of yours."], null],
];
const yaml = name => `rest:\n  - resource: ${here}/now.json\n    scan_interval: 60\n    sensor:\n      - name: "${name} now"\n        value_template: >-\n          {{ (value_json.channels["${name}"].now or {}).title\n             | default("Nothing listed") }}`;

function copier(text) {
  const box = make("pre", {textContent: text}), button = make("button", {type: "button", textContent: "Copy"});
  button.onclick = async () => {
    try { await navigator.clipboard.writeText(box.textContent); button.textContent = "Copied"; }
    // A browser only copies by itself on a secure address, so here the text is chosen for Ctrl+C.
    catch { getSelection().selectAllChildren(box); button.textContent = "Ctrl+C"; }
    setTimeout(() => button.textContent = "Copy", 2000);
  };
  return make("div", {className: "copy"}, box, button);
}

function players(d) {
  const lines = d.playlist ? [["Any player that takes a playlist", ["Use this in place of your own playlist. It holds the same streams, and every channel finds its guide by itself."], "/playlist.m3u"], ...PLAYERS] : PLAYERS;
  const name = d.channels.length ? d.channels[0].name : "BBC One", mark = d.playlist + name;
  if ($("players").dataset.mark === mark) return;
  $("players").dataset.mark = mark;
  $("players").querySelectorAll("details").forEach(x => x.remove());
  lines.forEach(([title, steps, path], n) => $("players").append(make("details", {open: !n}, make("summary", {textContent: title}),
    make("div", {className: "steps"}, make("ol", {}, ...steps.map(s => make("li", {textContent: s}))), copier(path ? here + path : yaml(name))))));
}

const logo = c => /^https:/.test(c.logo || "") ? make("img", {className: "logo", src: c.logo, alt: "", loading: "lazy", referrerPolicy: "no-referrer"}) : make("span", {className: "none", textContent: (c.name || "?")[0]});

function show(d) {
  state = d;
  $("state").textContent = d.busy ? "Making the guide" : d.made ? `Made ${day(d.made)}, ${clock(d.made)}` : "No guide yet";
  $("again").disabled = d.busy || !d.channels.length && !d.playlist;
  $("n").textContent = d.channels.length;
  $("p").textContent = d.programmes.toLocaleString();
  $("to").textContent = d.last ? day(d.last) : "-";
  $("left").textContent = d.calls_left === null ? "-" : d.calls_left.toLocaleString();
  const free = d.plan === "free";
  $("note").hidden = !d.wrong && !free;
  $("note").replaceChildren(...(d.wrong ? [d.wrong + (d.made ? " The last guide is still being given out." : "")] : ["A free key gives yesterday's guide, to try everything out. Today and the days ahead come with the ", make("a", {href: "https://tvguideapi.com/pricing", textContent: "Live plan"}), "."]));
  if (document.activeElement !== $("country") && !$("country").value) $("country").value = d.country;
  $("list").replaceChildren(...d.channels.map(c => {
    const on = c.now, part = on && 100 * (Date.now() - new Date(on.start)) / (new Date(on.stop) - new Date(on.start));
    const bar = make("i"); if (on) bar.style.width = Math.min(100, part) + "%";
    return make("div", {className: "row"}, logo(c), make("div", {className: "cut", textContent: c.name}),
      make("div", {className: "on"}, ...(on ? [make("div", {className: "cut", textContent: on.title}), make("small", {textContent: `until ${clock(on.stop)}`}), make("div", {className: "bar"}, bar)] : [make("small", {textContent: d.busy ? "Coming" : "Nothing listed now"})])),
      make("button", {type: "button", textContent: "Remove", onclick: () => send("remove", {id: c.id})}));
  }));
  if (!d.channels.length) $("list").append(make("p", {className: "empty", textContent: "No channels yet. Search for one above."}));
  $("openbox").hidden = !d.open.length;
  $("open").replaceChildren(...d.open.flatMap(o => [
    make("div", {className: "row plain"}, make("div", {}, make("div", {className: "cut", textContent: o.name}), make("small", {textContent: o.maybe.length ? "Is it one of these?" : "Search for it above, or leave it out"})), make("button", {type: "button", textContent: "Leave out", onclick: () => send("match", {yours: o.yours})})),
    ...(o.maybe.length ? [make("div", {className: "maybe"}, ...o.maybe.map(m => make("button", {type: "button", textContent: m.name, title: `${m.name}, ${m.country || "country not known"}`, onclick: () => send("match", {yours: o.yours, guide: m.id, name: m.name})})))] : [])]));
  players(d);
  clearTimeout(soon);
  soon = setTimeout(look, d.busy ? 2000 : 30000);
}

async function look() {
  try { show(await (await fetch("/api/state")).json()); }
  catch { $("state").textContent = "The guide server does not answer"; clearTimeout(soon); soon = setTimeout(look, 5000); }
}
async function send(what, body = {}) {
  const got = await fetch("/api/" + what, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (got.ok) show(await got.json());
}
$("again").onclick = () => send("refresh");
$("find").onsubmit = async e => {
  e.preventDefault();
  const q = $("q").value.trim();
  if (q.length < 2) return;
  $("found").replaceChildren(make("p", {className: "empty", textContent: "Searching"}));
  let rows, wrong = "No channel goes by that name there. Try a shorter one, or leave the country out.";
  try {
    const got = await fetch(`/api/search?q=${encodeURIComponent(q)}&country=${encodeURIComponent($("country").value)}`);
    rows = await got.json();
    if (!got.ok) { wrong = rows.error; rows = []; }
  } catch { wrong = "The guide server does not answer."; rows = []; }
  const have = new Set(state ? state.channels.map(c => c.id) : []);
  $("found").replaceChildren(...rows.map(c => {
    const add = make("button", {type: "button", textContent: have.has(c.id) ? "Added" : "Add", disabled: have.has(c.id)});
    add.onclick = () => { add.disabled = true; add.textContent = "Added"; send("add", c); };
    return make("div", {className: "row"}, logo(c), make("div", {className: "cut", textContent: c.name}), make("small", {className: "on", textContent: c.country || ""}), add);
  }));
  if (!rows.length) $("found").append(make("p", {className: "empty", textContent: wrong}));
};
look();
</script>
</body>
</html>
"""
