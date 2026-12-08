"use strict";
/* Dashboard for seven dollar markets. The server sends the numbers, this file draws them in Bangla or English. */
const $ = (q, e = document) => e.querySelector(q), $$ = (q, e = document) => [...e.querySelectorAll(q)], root = document.documentElement;
const mem = {get: (k, d) => { try { return localStorage.getItem(k) ?? d } catch (e) { return d } }, set: (k, v) => { try { localStorage.setItem(k, v) } catch (e) {} }};
let lang = mem.get("lang", "bn"), view = "trade", S = null, err = null, off = false, M = mem.get("market", "EUR"), frame = mem.get("frame", "5m"), tab = "pos", chart = null, rev = -1, histN = null;
let ind = new Set(mem.get("ind", "").split(",").filter(Boolean)), style = mem.get("style", "win"), horizon = 1, gridT = .2, gridS = .75, cost = +mem.get("cost", 1);
const tk = {side: 1, type: "market", price: "", size: "risk", risk: +mem.get("risk", 1), lot: +mem.get("lot", .1), sl: true, slp: 40, tp: true, tpp: 11, tr: false, trp: 30, day: true, sig: false};
let real = false;                                                                // Live: the numbers to type into a broker; the demo account is not touched
const C = {};                                                                    // answers that are loaded once and kept
const T = (b, e) => lang === "bn" ? b : e;
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const num = x => lang === "bn" ? String(x).replace(/\d/g, d => "০১২৩৪৫৬৭৮৯"[d]) : String(x);
const p4 = x => x.toFixed(4), sg = (x, d = 0) => (x < 0 ? "−" : "+") + Math.abs(x).toFixed(d), cls = x => x >= 0 ? "up" : "down", money = x => sg(x, 2) + T(" ইউরো", " EUR");
const thousand = x => Math.round(x).toLocaleString("en-US");
const DAYS = {bn: ["রবি", "সোম", "মঙ্গল", "বুধ", "বৃহস্পতি", "শুক্র", "শনি"], en: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]};
const MON = {bn: ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"], en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]};
const dk = t => new Date(t + 6 * 36e5);                                     // Dhaka has no summer time: shift by 6 hours and read as UTC
const hm = t => { const d = dk(t), h = d.getUTCHours(), m = String(d.getUTCMinutes()).padStart(2, "0"), k = h % 12 || 12;
  return lang === "en" ? `${k}:${m} ${h < 12 ? "AM" : "PM"}` : `${h < 4 || h >= 20 ? "রাত" : h < 6 ? "ভোর" : h < 12 ? "সকাল" : h < 15 ? "দুপুর" : h < 18 ? "বিকাল" : "সন্ধ্যা"} ${num(k)}:${num(m)}` };
const dayOf = d => `${DAYS[lang][d.getUTCDay()]}${lang === "bn" ? "বার" : ""}, ${num(d.getUTCDate())} ${MON[lang][d.getUTCMonth()]}`;
const dm = t => dayOf(dk(t)), ds = s => dayOf(new Date(s + "T00:00:00Z")), short = s => { const d = new Date(s + "T00:00:00Z"); return `${num(d.getUTCDate())} ${MON[lang][d.getUTCMonth()]}` };
const left = x => { const m = Math.max(0, Math.floor(x / 6e4)), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60);
  return (d ? num(d) + T(" দিন ", " d ") : "") + (h ? num(h) + T(" ঘণ্টা ", " h ") : "") + num(m % 60) + T(" মিনিট", " min") };
const css = v => getComputedStyle(root).getPropertyValue(v).trim();
const WHY = k => ({stop: "Stop loss", target: "Take profit", time: T("সময় শেষ", "Time is up"), hand: T("নিজে বন্ধ", "Closed by hand"), stop_out: T("Margin শেষ", "Margin ran out"), no_margin: T("Margin ছিল না", "Not enough margin")}[k] || "");
const STYLE = {win: ["বেশি জেতা", "More wins"], big: ["বড় লাভ", "Bigger gains"], run: ["Target ছাড়া", "No target"]};
const NO = k => ({sl_side: T("Stop loss ভুল দিকে। BUY হলে নিচে, SELL হলে উপরে দিন।", "The stop loss is on the wrong side: below the price for BUY, above it for SELL."), tp_side: T("Take profit ভুল দিকে। BUY হলে উপরে, SELL হলে নিচে দিন।", "The take profit is on the wrong side: above the price for BUY, below it for SELL."),
  margin: T("Margin কম। পরিমাণ কমান।", "Not enough free margin. Choose a smaller size."), limit_side: T("Limit BUY এখনকার দামের নিচে, limit SELL উপরে দিতে হয়।", "A limit BUY goes below the price now, a limit SELL above it."), stop_side: T("Stop BUY এখনকার দামের উপরে, stop SELL নিচে দিতে হয়।", "A stop BUY goes above the price now, a stop SELL below it."),
  no_price: T("Order-এর দাম লিখুন।", "Enter the price of the order."), bad_number: T("সংখ্যাটা ঠিক নেই। সবচেয়ে ছোট ট্রেড ০.০১ lot।", "That number is not valid. The smallest trade is 0.01 lot."), gone: T("এই ট্রেড আর নেই।", "This trade no longer exists."), closed: T("শনি ও রবিবার বাজার বন্ধ।", "The market is closed on Saturday and Sunday."), no_quote: T("এই market-এর দাম এখন আসছে না।", "No price for this market right now.")}[k] || k);
const now = () => S.clock.now + (Date.now() - S.got), Q = (m = M) => S.markets[m], fp = (x, m = M) => x.toFixed(Q(m).digits), f5 = (x, m = M) => x.toFixed(Q(m).digits + 1), usd = (x, d = 2) => (x < 0 ? "−" : "") + "$" + Math.abs(x).toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d}), usds = x => (x >= 0 ? "+" : "") + usd(x), half = (m = M) => Q(m).spread * Q(m).pip / 2;
const el = h => { const t = document.createElement("template"); t.innerHTML = h.trim(); return t.content.firstElementChild };
const IC = {trade: '<path d="M7 4v3M7 15v4M4.500 7h5v8h-5zM17 5v4M17 16v3M14.500 9h5v7h-5z"/>', pred: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>', acc: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>', journal: '<path d="M6 3h12v18H6zM9 8h6M9 12h6M9 16h3"/>', news: '<path d="M4 5h13v14H6a2 2 0 01-2-2zM17 9h3v8a2 2 0 01-2 2M7 9h7M7 13h7"/>', lab: '<path d="M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M8 15h8"/>', learn: '<path d="M12 6c-2-2-5-2-8-2v14c3 0 6 0 8 2 2-2 5-2 8-2V4c-3 0-6 0-8 2zM12 6v14"/>'};
const VIEWS = [["trade", "ট্রেড", "Trade"], ["pred", "প্রেডিকশন", "Prediction"], ["acc", "Accuracy", "Accuracy"], ["journal", "আমার ট্রেড", "Journal"], ["news", "খবর", "News"], ["lab", "কৌশল", "Strategies"], ["learn", "শিখুন", "Learn"]];

async function api(path, body) {
  const r = await fetch("/api/" + path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}), j = await r.json();
  if (!r.ok) throw Error(j.refused ? NO(j.error) : j.error || r.status);
  return j;
}
function toast(t) { const e = $("#toast"); e.textContent = t; e.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove("on"), 5000) }
function setAccount(a) {
  const n = a.history.length;
  if (histN !== null && n > histN) for (const h of a.history.slice(Math.max(histN, n - 3))) if (h.why !== "hand") toast(`USD/${h.m}: ${WHY(h.why)}, ${usds(h.pnl)}`);
  histN = n; S.account = a; rev = a.rev;
}
async function loadState() {
  try { const s = await api("state"), first = !S; s.got = Date.now(); const a = s.account; S = s; if (!S.markets[M]) M = Object.keys(S.markets)[0]; setAccount(a); err = null; off = false;
    if (first) { useSignal(false); draw() } else { bar(); if (view === "trade") { watch(); sayBox(); chartHead(); predLines(); getCandles() } } }
  catch (e) { err = e.message; if (!S) draw(); else { off = true; bar() } }
}
async function tick() {
  if (!S || document.hidden) return;
  try { const t = await api("tick?m=" + M); off = false; let d = 0;
    for (const m in t.p) if (S.markets[m]) { const q = S.markets[m], v = t.p[m]; if (m === M) d = v[0] - q.price; q.price = v[0]; q.at = v[1]; q.live = v[2] }
    if (t.rev !== rev) { setAccount(await api("account")); if (view === "trade") { dock(); lines() } else if (view === "journal") draw() }
    bar(); if (view === "trade") { watch(); chartHead(d); liveCandle(); ticketNumbers(); dockNumbers() }
  } catch (e) { off = true; bar() }
}
/* the same sums as the server, with the newest price */
const outPrice = p => Q(p.m).price - p.side * half(p.m), profit = p => p.side * (outPrice(p) - p.entry) * p.usd / outPrice(p);
function sums() { const a = S.account, pl = a.positions.reduce((x, p) => x + (Q(p.m) ? profit(p) : 0), 0), u = a.positions.reduce((x, p) => x + p.usd, 0) / a.leverage, eq = a.balance + pl; return {pl, u, eq, free: eq - u, level: u ? eq / u * 100 : null} }

/* ---------- frame ---------- */
function nav() {
  $("#nav").innerHTML = VIEWS.map(([k, b, e]) => `<button data-v="${k}" ${k === view ? 'aria-current="page"' : ""}><svg viewBox="0 0 24 24" aria-hidden="true">${IC[k]}</svg>${T(b, e)}</button>`).join("");
  $("#nav").onclick = e => { const b = e.target.closest("button"); if (b) { view = b.dataset.v; draw(); $("main").scrollTop = 0; if (innerWidth < 981) scrollTo(0, 0) } };
}
function bar() {
  let h = `<div class="seg" id="mode" role="group"><button data-mode="0" aria-pressed="${!real}">Demo</button><button data-mode="1" aria-pressed="${real}">Live</button></div>`;
  if (S) { const s = sums(), age = (Date.now() - Q().at) / 1000, [c, w] = off ? ["--down", T("Dashboard বন্ধ: Terminal দেখুন", "Dashboard stopped: check Terminal")] : S.clock.state === "closed" ? ["--dim", T("বাজার বন্ধ", "Market closed")] : age > 900 ? ["--gold", T("দাম পুরোনো", "Price is delayed")] : ["--up", T("লাইভ", "Live")];
    const i = [["Demo balance", usd(S.account.balance)], ["Demo equity", usd(s.eq)], [T("খোলা লাভ-লস", "Open profit"), usds(s.pl), cls(s.pl)], ["Free margin", usd(s.free)], ["Margin level", s.level ? s.level.toFixed(0) + "%" : "–", s.level && s.level < 100 ? "down" : ""]];
    h += `<div class="acct">${i.map(([t, v, k = ""]) => `<div><span>${t}</span><b class="${k}">${v}</b></div>`).join("")}</div><div class="sp"></div><div class="live" style="--c:var(${c})"><b>${w}</b> Yahoo Finance, ${hm(Q().at)}</div>` }
  else h += `<div class="sp"></div>`;
  $("#top").innerHTML = h + `<div class="seg" role="group" aria-label="Language"><button data-l="bn" aria-pressed="${lang === "bn"}">বাংলা</button><button data-l="en" aria-pressed="${lang === "en"}">English</button></div>
    <button class="icon" id="theme" aria-label="${T("Dark বা light", "Dark or light")}" title="${T("Dark বা light", "Dark or light")}"><svg viewBox="0 0 24 24">${root.dataset.theme === "dark" ? '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600L7 7M17 17l1.400 1.400M18.400 5.600L17 7M7 17l-1.400 1.400"/>' : '<path d="M20 14a8 8 0 01-10-10 8 8 0 1010 10z"/>'}</svg></button>`;
}
$("#top").onclick = e => {
  const l = e.target.closest("[data-l]");
  if (l && l.dataset.l !== lang) { lang = l.dataset.l; mem.set("lang", lang); draw() }
  const md = e.target.closest("[data-mode]"); if (md && real !== (md.dataset.mode === "1")) { real = !real; if (view !== "trade") { view = "trade"; draw() } else { bar(); ticket() } }
  if (e.target.closest("#theme")) { const t = root.dataset.theme === "dark" ? "light" : "dark"; root.dataset.theme = t; mem.set("theme", t); draw() }
};
function draw() {
  root.lang = lang; nav(); bar(); document.title = "USD markets";
  if (chart) { chart.api.remove(); chart = null }
  const m = $("#main");
  if (!S) { m.innerHTML = `<div class="load"><div>${err ? `<h2>${T("বাজারের দাম আনা যায়নি", "Could not load market prices")}</h2><p>${T("Internet সংযোগ দেখুন। একটু পরপর আবার চেষ্টা হচ্ছে।", "Check the internet connection. The dashboard keeps trying.")}</p><p>${esc(err)}</p>` : `<h2>${T("৭টা market-এর আসল দাম আনা হচ্ছে", "Loading real prices of 7 markets")}</h2><p>${T("প্রথমবার এক মিনিটের মতো লাগতে পারে।", "The first time can take about a minute.")}</p>`}</div></div>`; return }
  m.innerHTML = ""; m.append(PAGES[view]()); if (view === "trade") { watch(); chartHead(); sayBox(); ticket(); dock(); makeChart() }
}
/* load once, keep, draw again */
function need(key, path) { if (C[key]) return C[key]; if (!need[key]) { need[key] = 1; api(path).then(r => { C[key] = r; need[key] = 0; if (view !== "trade") { const y = $("main").scrollTop; draw(); $("main").scrollTop = y } }).catch(e => { setTimeout(() => need[key] = 0, 4000) }) } return null }
const wait = t => `<p class="note">${t || T("হিসাব হচ্ছে", "Working it out")}…</p>`;
function choose(m) { M = m; mem.set("market", m); useSignal(false); if (view === "trade") { watch(); chartHead(); sayBox(); ticket(); dock(); makeChart() } else draw() }

/* ---------- trading screen ---------- */
const trade = () => el(`<div class="desk"><div class="watch"></div><section class="chartp"><div class="bar" id="ch"></div><div id="chart"><div class="msg">${T("Chart আসছে", "Loading the chart")}</div></div></section><aside class="side"><div id="say"></div><div class="ticket"></div></aside><section class="dock"></section></div>`);
const chip = s => s > 0 ? `<span class="chip b">BUY</span>` : s < 0 ? `<span class="chip s">SELL</span>` : `<span class="chip n">${T("নেই", "none")}</span>`;
function watch() {
  const w = $(".watch"), y = w.scrollTop, x = w.scrollLeft;
  w.innerHTML = Object.keys(S.markets).map(m => { const q = Q(m), c = (q.price / q.bar.open - 1) * 100; return `<button data-m="${m}" aria-pressed="${m === M}"><b>USD/${m}</b><b class="n">${fp(q.price, m)}</b><small>1D ${chip(q.side)}</small><small class="n ${cls(c)}" style="color:var(--${c >= 0 ? "up" : "down"})">${sg(c, 2)}%</small></button>` }).join("");
  w.scrollTop = y; w.scrollLeft = x; w.onclick = e => { const b = e.target.closest("button"); if (b && b.dataset.m !== M) choose(b.dataset.m) };
}
function chartHead(d = 0) {
  const q = Q(), mv = (q.price - q.bar.open) / q.pip, h = $("#ch");
  if (h.dataset.k !== M + lang + frame + [...ind] + root.dataset.theme) {
    h.dataset.k = M + lang + frame + [...ind] + root.dataset.theme;
    h.innerHTML = `<span class="pair">USD/${M}</span><span class="now"></span><b class="mv"></b><div class="seg" id="tf">${["1m", "5m", "15m", "1h", "1d"].map(f => `<button data-f="${f}" aria-pressed="${f === frame}">${f.toUpperCase().replace("M", "m")}</button>`).join("")}</div><div class="seg" id="in">${[["ma20", "MA 20"], ["ma50", "MA 50"], ["rsi", "RSI"]].concat(frame === "1d" ? [["old", T("আগের প্রেডিকশন", "Past predictions")]] : []).map(([k, t]) => `<button data-i="${k}" aria-pressed="${ind.has(k)}">${t}</button>`).join("")}</div>${frame === "1d" ? `<span class="key" style="--c:var(--gold)">${T("আগামী ৫ দিনের প্রেডিকশন ও ৮০% সীমা", "Prediction for 5 days and 80% range")}</span>` : `<button class="goldb" data-f="1d">${T("প্রেডিকশন দেখুন: 1D", "See the prediction: 1D")}</button>`}`;
    h.onclick = e => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.f) { frame = b.dataset.f; mem.set("frame", frame); chart.fit = true; chart.last = null } else { ind.has(b.dataset.i) ? ind.delete(b.dataset.i) : ind.add(b.dataset.i); mem.set("ind", [...ind].join(",")) } chartHead(); makeChart() };
  }
  const n = $(".now", h); n.textContent = f5(q.price); if (d) { n.classList.remove("tick-u", "tick-d"); void n.offsetWidth; n.classList.add(d > 0 ? "tick-u" : "tick-d") }
  const v = $(".mv", h); v.className = "mv " + cls(mv); v.textContent = sg(mv) + " pips";
}
function sayBox() {
  const c = S.clock, n = now(), q = Q(), go = c.state === "go" && q.side, span = c.exit - c.start, inday = c.state === "go" || c.state === "late"; let k = "", big, txt;
  if (go) { k = q.side > 0 ? "buy" : "sell"; big = q.side > 0 ? `BUY USD/${M}` : `SELL USD/${M}`; txt = T(`1D সিগন্যাল। ঢোকার সময় আছে আর ${left(c.enter_until - n)}।`, `1D signal. You can enter for another ${left(c.enter_until - n)}.`) }
  else if (c.state === "go") { big = T("আজ সিগন্যাল নেই", "No signal today"); txt = T("প্রেডিকশন দিনের প্রথম দামের এত কাছে যে spread-এর খরচও উঠবে না।", "The prediction is so close to the first price that it would not pay the spread.") }
  else { big = T("নতুন সিগন্যালের অপেক্ষা", "Waiting for the next signal"); txt = {late: q.side ? T(`আজ ছিল ${q.side > 0 ? "BUY" : "SELL"}, ঢোকার সময় শেষ।`, `Today it was ${q.side > 0 ? "BUY" : "SELL"}; the entry time is over.`) : T("আজ এই market-এ সিগন্যাল ছিল না।", "No signal in this market today."), wait: T("নতুন দিনের প্রথম দাম আসছে।", "The first price of the new day is on its way."), closed: T("শনি ও রবিবার বাজার বন্ধ।", "The market is closed on Saturday and Sunday.")}[c.state] + (c.next > n ? " " + T(`পরেরটা ${dm(c.next)}, ${hm(c.next)} (আর ${left(c.next - n)})।`, `Next: ${dm(c.next)}, ${hm(c.next)} (in ${left(c.next - n)}).`) : "") }
  const x = Math.min(100, Math.max(0, (n - c.start) / span * 100)), w = (c.enter_until - c.start) / span * 100;
  $("#say").innerHTML = `<div class="say ${k}"><div class="big">${big}</div><p>${txt}</p>${inday ? `<div class="track"><div class="win" style="width:${w}%"></div><div class="pin" style="left:${x}%"></div><span style="left:0">${T("ঢুকুন", "Enter")} ${hm(c.start)} – ${hm(c.enter_until)}</span><span style="right:0">${T("বের হন", "Leave")} ${hm(c.exit)}</span></div>` : ""}${go ? `<button class="ghost" style="width:100%">${T("সিগন্যাল দিয়ে order ভরুন", "Fill the order with this signal")}</button>` : ""}</div>`;
  const b = $("#say button"); if (b) b.onclick = () => { useSignal(true); ticket(); toast(T("Order ভরা হয়েছে, নিচে দেখে বোতাম চাপুন", "The order is filled in. Check it and press the button")) };
}
/* stop and target as tested: 75% of the average daily range, and the share of the chosen style */
function useSignal(on) { const q = Q(), s = S.styles[style]; tk.side = q.side || 1; tk.type = "market"; tk.sl = true; tk.slp = q.stop; tk.tp = !!s; tk.tpp = Math.max(1, Math.round(q.stop * (s || .2) / S.stop_share)); tk.tr = false; tk.trp = q.stop; tk.day = true; tk.sig = on; tk.price = fp(q.price) }
function order() {
  const q = Q(), d = tk.side, e = tk.type === "market" ? q.price + d * half() : +tk.price || 0, sl = tk.sl ? e - d * tk.slp * q.pip : null, tp = tk.tp ? e + d * tk.tpp * q.pip : null, z = sums();
  let u = tk.size === "lot" ? tk.lot * 1e5 : sl ? S.account.balance * tk.risk / 100 / (tk.slp * q.pip / sl) : 0; u = Math.floor(u / 1000 + 1e-6) * 1000;
  return {e, sl, tp, u, lose: sl ? u * tk.slp * q.pip / sl : null, gain: tp ? u * tk.tpp * q.pip / tp : null, margin: u / S.account.leverage, free: z.free, pipv: u * q.pip / q.price, spread: u * q.spread * q.pip / q.price};
}
/* the order as a broker writes it; some pairs are quoted the other way round there */
function brokerText() {
  const q = Q(), o = order(), f = q.flip, v = x => f ? (1 / x).toFixed(4) : fp(x), d = f ? -tk.side : tk.side;
  return [`${f || "USD" + M}   ${d > 0 ? "BUY" : "SELL"}${tk.type === "market" ? "" : " " + tk.type.toUpperCase()}`, `${tk.type === "market" ? "Price now  " : "Order price"}  ${v(o.e)}`].concat(o.sl ? [`Stop loss    ${v(o.sl)}`] : [], o.tp ? [`Take profit  ${v(o.tp)}`] : [], [`Size         ${(o.u * (f ? o.e : 1) / 1e5).toFixed(2)} lot`]).join("\n");
}
function ticket() {
  const q = Q(), seg = (k, a) => `<div class="seg full" data-k="${k}">${a.map(([v, t]) => `<button type="button" data-x="${v}" aria-pressed="${String(tk[k]) === String(v)}">${t}</button>`).join("")}</div>`, step = q.pip, box = $(".ticket");
  const lim = (k, t) => `<div class="f"><label><input type="checkbox" data-c="${k}" ${tk[k] ? "checked" : ""}>${t}</label><div class="duo"><input type="number" min="1" step="1" data-n="${k}p" value="${tk[k + "p"]}" ${tk[k] ? "" : "disabled"} aria-label="${t} (pips)"><em data-o="${k}"></em></div></div>`;
  box.innerHTML = `<div class="sides"><button class="s" data-s="-1" aria-pressed="${tk.side < 0}">SELL<b data-o="bid"></b></button><button class="b" data-s="1" aria-pressed="${tk.side > 0}">BUY<b data-o="ask"></b></button></div>
    ${seg("type", [["market", "Market"], ["limit", "Limit"], ["stop", "Stop"]])}
    ${tk.type === "market" ? "" : `<div class="f"><span>${T("Order-এর দাম", "Order price")}</span><input type="number" step="${step}" data-n="price" value="${tk.price}"></div>`}
    <div class="f"><span>${T("পরিমাণ", "Size")}</span>${seg("size", [["risk", T("ঝুঁকি %", "Risk %")], ["lot", "Lot"]])}</div>
    <div class="f"><span>${tk.size === "risk" ? T("Balance-এর কত %", "% of balance") : T("কত lot", "Lots")}</span>${tk.size === "risk" ? `<input type="number" min="0.1" max="10" step="0.1" data-n="risk" value="${tk.risk}">` : `<input type="number" min="0.01" max="100" step="0.01" data-n="lot" value="${tk.lot}">`}</div>
    ${lim("sl", "Stop loss")}${lim("tp", "Take profit")}${lim("tr", "Trailing stop")}
    <label class="f" style="grid-template-columns:1fr"><span style="display:flex;gap:7px;align-items:center"><input type="checkbox" data-c="day" ${tk.day ? "checked" : ""}>${T("দিন শেষে নিজে বন্ধ হোক", "Close at the end of the trading day")}</span></label>
    <div class="sum"></div>${real ? `<pre id="bt"></pre><p class="note" style="font-size:14px">${T("Live: এই order আপনি নিজে broker-এর app-এ বসাবেন। এই সাইট আসল order পাঠায় না। পরিমাণ হিসাব হয়েছে উপরের demo balance থেকে, নিজের টাকা অনুযায়ী বদলান।", "Live: you place this order yourself in your broker's app. This site sends no real orders. The size is worked out from the demo balance above; change it to fit your own money.")}</p><button class="go" style="background:var(--fg);color:var(--bg)" id="copy">${T("Broker-এর জন্য copy করুন", "Copy for the broker")}</button>` : ""}<button ${real ? "hidden" : ""} class="go ${tk.side < 0 ? "s" : ""}" id="go">${T("Demo", "Demo")} ${tk.side > 0 ? "BUY" : "SELL"} ${tk.type === "market" ? "" : tk.type}</button>`;
  box.onclick = async e => { const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.s) { if (tk.sig && +b.dataset.s !== Q().side) tk.sig = false; tk.side = +b.dataset.s; ticket() }
    else if (b.dataset.x) { const k = b.parentNode.dataset.k; if (k === "size" && b.dataset.x === "lot") tk.lot = Math.max(.01, order().u / 1e5); tk[k] = b.dataset.x; if (k === "type" && tk.type !== "market") { const q = Q(); tk.price = fp(q.price + (tk.type === "stop" ? 1 : -1) * tk.side * 20 * q.pip) } ticket() }
    else if (b.id === "copy") { try { await navigator.clipboard.writeText(brokerText()); toast(T("Copy হয়েছে, এবার broker-এর app-এ লিখুন", "Copied. Now enter it in your broker's app")) } catch (x) { toast(T("Copy হয়নি, লেখাটা select করে নিন", "Could not copy. Select the text instead")) } }
    else if (b.id === "go") { const o = order(); b.disabled = true;
      try { if (tk.size === "risk" && !tk.sl) throw Error(T("ঝুঁকি দিয়ে পরিমাণ বের করতে stop loss লাগে। Stop loss চালু করুন বা lot বাছুন।", "Sizing by risk needs a stop loss. Switch it on or choose lots.")); const q = Q();
        setAccount(await api("order", {m: M, side: tk.side, type: tk.type, price: tk.type === "market" ? null : tk.price, usd: o.u, sl: o.sl, tp: o.tp, trail: tk.tr ? tk.trp : null, until: tk.day ? "day" : null, signal: S.clock.state === "go" && tk.side === q.side && tk.type === "market"}));
        tab = tk.type === "market" ? "pos" : "ord"; toast(tk.type === "market" ? T("Demo ট্রেড খোলা হয়েছে", "Demo trade opened") : T("Order বসানো হয়েছে", "Order placed")); dock(); lines(); bar() } catch (x) { toast(x.message) } b.disabled = false } };
  box.oninput = e => { const d = e.target.dataset; if (d.c) { tk[d.c] = e.target.checked; const n = $(`[data-n=${d.c}p]`, box); if (n) n.disabled = !tk[d.c] } if (d.n) { tk[d.n] = d.n === "price" ? e.target.value : Math.max(0, +e.target.value); if (d.n === "risk" || d.n === "lot") mem.set(d.n, tk[d.n]) } ticketNumbers() };
  ticketNumbers();
}
function ticketNumbers() {
  const box = $(".ticket"), q = Q(), o = order(), set = (k, v) => { const e = $(`[data-o=${k}]`, box); if (e) e.textContent = v }; if (!$(".sum", box)) return;
  set("bid", f5(q.price - half())); set("ask", f5(q.price + half())); set("sl", o.sl ? fp(o.sl) : "pips"); set("tp", o.tp ? fp(o.tp) : "pips"); set("tr", "pips");
  const r = [[T("পরিমাণ", "Size"), `${(o.u / 1e5).toFixed(2)} lot (${usd(o.u, 0)})`], [T("Stop লাগলে", "If the stop is hit"), o.lose != null ? `<span class="down">${usd(-o.lose)}</span>` : "–"], [T("Target লাগলে", "If the target is hit"), o.gain != null ? `<span class="up">${usds(o.gain)}</span>` : "–"], [T("সমান সমান হতে জিততে হবে", "Wins needed to break even"), o.lose && o.gain ? `${Math.round(o.lose / (o.lose + o.gain) * 100)}%` : "–"], [T("Margin লাগবে", "Margin needed"), `<span class="${o.margin > o.free ? "down" : ""}">${usd(o.margin)}</span>`], [T("১ pip = ", "1 pip = ") + "", usd(o.pipv)], [T("Spread-এর খরচ", "Cost of the spread"), `${usd(o.spread)} (${q.spread} pip)`]];
  const bt = $("#bt"); if (bt) bt.textContent = brokerText();
  $(".sum", box).innerHTML = r.map(([a, b]) => `<span>${a}</span><b>${b}</b>`).join("");
}
function dock() {
  const a = S.account, d = $(".dock"), L = [["pos", T("খোলা ট্রেড", "Positions"), a.positions.length], ["ord", T("অপেক্ষায় থাকা order", "Orders"), a.orders.length], ["his", T("শেষ হওয়া", "History"), a.history.length]], side = s => chip(s); let h;
  if (tab === "pos") h = a.positions.length ? table(["Market", T("দিক", "Side"), "Lot", T("ঢোকার দাম", "Entry"), T("এখন", "Now"), "Stop loss", "Take profit", "Pips", T("লাভ-লস", "Profit"), ""], a.positions.map(p => [`<b>USD/${p.m}</b>`, side(p.side), (p.usd / 1e5).toFixed(2), f5(p.entry, p.m), `<span data-p="${p.id}"></span>`, p.sl ? fp(p.sl, p.m) + (p.trail ? ` (${T("চলমান", "trailing")})` : "") : "–", p.tp ? fp(p.tp, p.m) : "–", `<span data-i="${p.id}"></span>`, `<b data-g="${p.id}"></b>`, `<button class="mini" data-e="${p.id}">${T("বদলান", "Edit")}</button> <button class="mini" data-h="${p.id}">½</button> <button class="mini" data-x="${p.id}">${T("বন্ধ", "Close")}</button>`])) : `<div class="empty"><b>${T("কীভাবে শুরু করবেন", "How to start")}</b><ol><li>${T("বামের তালিকা থেকে একটা market বাছুন। সবুজ BUY বা লাল SELL মানে আজকের সিগন্যাল।", "Pick a market in the list on the left. Green BUY or red SELL is the signal of the day.")}</li><li>${T("ডানে নিচের বড় “Demo” বোতাম চাপুন। টাকা demo, দাম আসল।", "Press the large “Demo” button at the bottom right. The money is demo, the prices are real.")}</li><li>${T("ট্রেডটা এখানে আসবে, লাভ-লস নিজে থেকে বদলাবে। “বন্ধ” চাপলে শেষ।", "The trade appears here and its profit changes by itself. Press “Close” to end it.")}</li></ol></div>`;
  else if (tab === "ord") h = a.orders.length ? table(["Market", T("দিক", "Side"), T("ধরন", "Type"), "Lot", T("দাম", "Price"), "Stop loss", "Take profit", ""], a.orders.map(p => [`<b>USD/${p.m}</b>`, side(p.side), p.type, (p.usd / 1e5).toFixed(2), fp(p.price, p.m), p.sl ? fp(p.sl, p.m) : "–", p.tp ? fp(p.tp, p.m) : "–", `<button class="mini" data-e="${p.id}">${T("বদলান", "Edit")}</button> <button class="mini" data-c="${p.id}">${T("বাতিল", "Cancel")}</button>`])) : `<p class="empty">${T("অপেক্ষায় কোনো order নেই। Limit বা Stop order দিলে এখানে আসবে।", "No waiting orders. Limit and stop orders appear here.")}</p>`;
  else h = a.history.length ? histTable(a.history.slice(-40)) : `<p class="empty">${T("এখনো কোনো ট্রেড শেষ হয়নি।", "No finished trades yet.")}</p>`;
  d.innerHTML = `<div class="tabs" role="tablist">${L.map(([k, t, n]) => `<button role="tab" data-t="${k}" aria-selected="${k === tab}">${t} (${num(n)})</button>`).join("")}</div>${h}`; dockNumbers();
  d.onclick = async e => { const b = e.target.closest("button"); if (!b) return; const x = b.dataset;
    try { if (x.t) { tab = x.t; return dock() } if (x.e) return edit(+x.e); b.disabled = true;
      if (x.x) setAccount(await api("close", {id: +x.x})); if (x.h) { const p = a.positions.find(p => p.id === +x.h), u = Math.floor(p.usd / 2000) * 1000; if (!u) throw Error(T("এর চেয়ে ছোট করা যায় না।", "It cannot get any smaller.")); setAccount(await api("close", {id: p.id, usd: u})) } if (x.c) setAccount(await api("cancel", {id: +x.c}));
      if (x.x || x.h) toast(`${T("বন্ধ হয়েছে", "Closed")}: ${usds(S.account.history.at(-1).pnl)}`); dock(); lines(); bar() } catch (y) { toast(y.message); dock() } };
}
function dockNumbers() { for (const p of S.account.positions) { const g = $(`[data-g="${p.id}"]`); if (!g || !Q(p.m)) continue; const o = outPrice(p), v = profit(p), i = p.side * (o - p.entry) / Q(p.m).pip; g.textContent = usds(v); g.className = cls(v); $(`[data-p="${p.id}"]`).textContent = f5(o, p.m); const e = $(`[data-i="${p.id}"]`); e.textContent = sg(i, 1); e.className = cls(i) } }
const dt = t => `${short(dk(t).toISOString().slice(0, 10))}, ${hm(t)}`;
const histTable = h => table([T("বন্ধ", "Closed"), "Market", T("দিক", "Side"), "Lot", T("ঢোকার দাম", "Entry"), T("বের হওয়ার দাম", "Exit"), T("কেন বন্ধ", "Closed by"), "Pips", T("লাভ-লস", "Profit"), T("নোট", "Note")], [...h].reverse().map(p => [dt(p.closed), `<b>USD/${p.m}</b>`, chip(p.side), (p.usd / 1e5).toFixed(2), f5(p.entry, p.m), f5(p.exit, p.m), WHY(p.why), pip(p.pips), `<b class="${cls(p.pnl)}">${usds(p.pnl)}</b>`, esc(p.note || "")]));
function edit(id) {
  const p = S.account.positions.concat(S.account.orders).find(p => p.id === id), q = Q(p.m), v = x => x ? fp(x, p.m) : "", d = el(`<dialog><form method="dialog"><h2>USD/${p.m} ${p.side > 0 ? "BUY" : "SELL"}</h2>${[["sl", "Stop loss", v(p.sl)], ["tp", "Take profit", v(p.tp)]].map(([k, t, x]) => `<label class="f"><span>${t}</span><input type="number" name="${k}" step="${q.pip}" value="${x}"></label>`).join("")}<label class="f"><span>Trailing (pips)</span><input type="number" name="trail" step="1" min="0" value="${p.trail || ""}"></label><label class="f"><span>${T("নোট", "Note")}</span><input type="text" name="note" maxlength="300" value="${esc(p.note || "")}"></label><p class="note">${T("খালি রাখলে সেটা থাকবে না।", "Leave a field empty to switch it off.")}</p><div class="duo"><button class="ghost" type="button">${T("বাদ দিন", "Cancel")}</button><button class="go" type="submit">${T("রাখুন", "Save")}</button></div></form></dialog>`);
  document.body.append(d); d.showModal(); $(".ghost", d).onclick = () => d.close(); d.onclose = () => d.remove();
  $("form", d).onsubmit = async e => { e.preventDefault(); const f = new FormData(e.target); try { setAccount(await api("modify", {id, sl: f.get("sl"), tp: f.get("tp"), trail: +f.get("trail") || null, note: f.get("note")})); d.close(); dock(); lines(); toast(T("বদলানো হয়েছে", "Saved")) } catch (x) { toast(x.message) } };
}

/* ---------- candle chart ---------- */
function makeChart() {
  const L = LightweightCharts, boxy = $("#chart"); if (chart) { chart.api.remove(); chart = null } if (!$(".msg", boxy)) boxy.append(el(`<div class="msg">${T("Chart আসছে", "Loading the chart")}</div>`));
  const c = L.createChart(boxy, {autoSize: true, layout: {background: {color: "transparent"}, textColor: css("--dim"), fontSize: 13, fontFamily: "Anek, sans-serif", panes: {separatorColor: css("--line")}}, grid: {vertLines: {color: css("--line") + "40"}, horzLines: {color: css("--line") + "80"}}, rightPriceScale: {borderVisible: false}, timeScale: {borderVisible: false, timeVisible: true, rightOffset: 4}, crosshair: {mode: 0}, localization: {locale: "en-GB"}}), q = Q(), pf = {type: "price", precision: q.digits, minMove: q.pip};
  const s = c.addSeries(L.CandlestickSeries, {upColor: css("--up"), downColor: css("--down"), wickUpColor: css("--up"), wickDownColor: css("--down"), borderVisible: false, priceFormat: pf,
    autoscaleInfoProvider: f => { const r = f(); if (r && chart) for (const v of chart.want) { r.priceRange.minValue = Math.min(r.priceRange.minValue, v); r.priceRange.maxValue = Math.max(r.priceRange.maxValue, v) } return r }});
  const ln = (col, w, st = 0, pane = 0) => c.addSeries(L.LineSeries, {color: col, lineWidth: w, lineStyle: st, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, priceFormat: pf}, pane);
  chart = {api: c, s, ln: [], want: [], fit: true, last: null, data: []};
  if (frame === "1d") chart.pr = [ln(css("--gold"), 2, 2), ln(css("--gold") + "90", 1, 0), ln(css("--gold") + "90", 1, 0)];
  if (ind.has("ma20")) chart.ma20 = ln("#5aa9ff", 2); if (ind.has("ma50")) chart.ma50 = ln("#c58bff", 2);
  if (ind.has("rsi")) { chart.rsi = ln(css("--fg"), 2, 0, 1); chart.rsi.applyOptions({priceFormat: {type: "price", precision: 0, minMove: 1}}); for (const v of [30, 70]) chart.rsi.createPriceLine({price: v, color: css("--dim"), lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ""}); c.panes()[1].setHeight(90) }
  lines(); predLines().then(getCandles);
}
/* the model predicts days, so its line exists only on the 1D chart */
async function predLines() {
  const k = chart, m = M; if (!k?.pr) return;
  try { const all = (await api("track?m=" + m)).track; if (k !== chart || m !== M) return; const t = ind.has("old") ? all : all.slice(-1), f = Q().forecast, g = (a, b, c) => t.map(r => ({time: r.day, value: ind.has("old") ? r[a] : c(r)})).concat(f.map(r => ({time: r.day, value: r[b]}))), z = r => r.actual;
    k.pr[0].setData(g("forecast", "v", z)); k.pr[1].setData(g("low", "lo", z)); k.pr[2].setData(g("high", "hi", z)) } catch (e) {}
}
function lines() {
  if (!chart) return; chart.ln.forEach(l => chart.s.removePriceLine(l)); chart.ln = []; chart.want = [];
  const add = (v, k, t, st = 2) => { if (v) { chart.ln.push(chart.s.createPriceLine({price: v, color: css(k), lineWidth: 1, lineStyle: st, axisLabelVisible: true, title: t})); if (frame !== "1d") chart.want.push(v) } }, n = p => `${p.side > 0 ? "BUY" : "SELL"} ${(p.usd / 1e5).toFixed(2)}`;
  for (const p of S.account.positions) if (p.m === M) { add(p.entry, "--fg", n(p), 0); add(p.sl, "--down", "SL"); add(p.tp, "--up", "TP") }
  for (const p of S.account.orders) if (p.m === M) add(p.price, "--focus", `${p.type} ${n(p)}`);
}
function studies() {
  const k = chart, d = k.data, ma = n => { let s = 0; return d.map((b, i) => { s += b.close; if (i >= n) s -= d[i - n].close; return i >= n - 1 ? {time: b.time, value: s / n} : {time: b.time} }) }; if (k.ma20) k.ma20.setData(ma(20)); if (k.ma50) k.ma50.setData(ma(50));
  if (k.rsi) { let u = 0, v = 0; k.rsi.setData(d.map((b, i) => { if (!i) return {time: b.time}; const x = b.close - d[i - 1].close; u += (Math.max(x, 0) - u) / Math.min(i, 14); v += (Math.max(-x, 0) - v) / Math.min(i, 14); return i < 14 ? {time: b.time} : {time: b.time, value: u + v ? 100 * u / (u + v) : 50} })) }
}
async function getCandles() {
  const f = frame, k = chart, m = M; if (!k) return;
  try { const d = await api(`candles?m=${m}&tf=${f}`); if (k !== chart || f !== frame || m !== M) return; $("#chart .msg")?.remove(); k.data = d; k.s.setData(d); k.last = {...d.at(-1)}; studies();
    if (k.fit) { k.fit = false; const n = d.length; k.api.timeScale().setVisibleLogicalRange({from: n - Math.min(n, innerWidth < 700 ? 30 : f === "1d" ? 45 : 80), to: n + (f === "1d" ? 7 : 5)}) } liveCandle() }
  catch (e) { const x = $("#chart .msg"); if (x) x.textContent = T("Chart-এর দাম আসছে না, একটু পরে আবার চেষ্টা হবে।", "Chart prices are not arriving. Trying again soon.") }
}
/* the live price moves the last candle; a new candle starts when its time is over */
function liveCandle() {
  if (!chart?.last) return; const l = chart.last, p = Q().price, step = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600}[frame];
  if (step) { const t = Math.floor((Q().at / 1000 + 21600) / step) * step; if (t < l.time) return; if (t > l.time) chart.last = {time: t, open: p, high: p, low: p, close: p} }
  const q = chart.last; q.close = p; q.high = Math.max(q.high, p); q.low = Math.min(q.low, p); chart.s.update(q);
}

/* ---------- small charts ---------- */
function plot({w = 1000, h = 320, x, series = [], band, zero, tip, fmt = v => fp(v)}) {
  const pad = {l: 8, r: 62, t: 14, b: 28}, n = x.length, ys = series.flatMap(s => s.v.filter(v => v != null)).concat(band ? band.lo.concat(band.hi).filter(v => v != null) : [], zero != null ? [zero] : []);
  let a = Math.min(...ys), b = Math.max(...ys); const m = (b - a || 1) * .06; a -= m; b += m;
  const X = i => pad.l + (w - pad.l - pad.r) * (n > 1 ? i / (n - 1) : .5), Y = v => pad.t + (h - pad.t - pad.b) * (b - v) / (b - a), path = v => { let s = "", on = false; v.forEach((y, i) => { if (y == null) on = false; else { s += (on ? "L" : "M") + X(i).toFixed(1) + " " + Y(y).toFixed(1); on = true } }); return s };
  const raw = (b - a) / 4, mag = 10 ** Math.floor(Math.log10(raw)), st = [1, 2, 5, 10].map(k => k * mag).find(k => k >= raw); let g = "";
  for (let v = Math.ceil(a / st) * st; v < b; v += st) g += `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${w - pad.r + 8}" y="${Y(v) + 4}">${fmt(v)}</text>`;
  const every = Math.ceil(n / Math.max(3, w / 130)); x.forEach((d, i) => { if (i % every === 0) g += `<text x="${X(i)}" y="${h - 8}" text-anchor="${i ? "middle" : "start"}">${short(d)}</text>` });
  if (band) { const id = band.lo.map((v, i) => v == null ? -1 : i).filter(i => i >= 0); g += `<path d="${id.map((i, k) => (k ? "L" : "M") + X(i) + " " + Y(band.hi[i])).join("")}${id.reverse().map(i => "L" + X(i) + " " + Y(band.lo[i])).join("")}Z" fill="var(--gold)" opacity=".16"/>` }
  for (const s of series) g += `<path d="${path(s.v)}" fill="none" stroke="var(${s.c})" stroke-width="2.2" stroke-linejoin="round" ${s.dash ? 'stroke-dasharray="6 4"' : ""}/>`;
  const e = el(`<div class="box"><svg class="svg" viewBox="0 0 ${w} ${h}" role="img">${g}<line class="cur" y1="${pad.t}" y2="${h - pad.b}" stroke="var(--dim)" visibility="hidden"/></svg><div class="tip"></div></div>`), sv = $("svg", e), tp = $(".tip", e), cu = $(".cur", e);
  sv.onpointermove = v => { const r = sv.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round(((v.clientX - r.left) / r.width * w - pad.l) / (w - pad.l - pad.r) * (n - 1)))), px = X(i) / w * r.width; cu.setAttribute("x1", X(i)); cu.setAttribute("x2", X(i)); cu.setAttribute("visibility", "visible"); tp.innerHTML = `${ds(x[i])}<br>${tip(i)}`; tp.style.display = "block"; tp.style.top = "8px"; tp.style.left = (px > r.width / 2 ? px - tp.offsetWidth - 12 : px + 12) + "px" };
  sv.onpointerleave = () => { tp.style.display = "none"; cu.setAttribute("visibility", "hidden") }; return e;
}
const size = h => ({w: Math.min(1024, Math.max(340, innerWidth - (innerWidth < 981 ? 28 : 150))), h: innerWidth < 700 ? 240 : h});
const keys = a => `<div class="bar" style="padding:0">${a.map(([c, t]) => `<span class="key" style="--c:var(${c})">${t}</span>`).join("")}</div>`;
const table = (head, rows, txt = []) => `<div class="tbl"><table><thead><tr>${head.map((h, i) => `<th class="${txt.includes(i) ? "txt" : ""}">${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td class="${txt.includes(i) ? "txt" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const numbers = a => `<div class="nums">${a.map(([v, t, c = ""]) => `<div><b class="${c}">${v}</b><span>${t}</span></div>`).join("")}</div>`;
const pip = x => `<span class="${cls(x)}">${sg(x, 1)}</span>`;

/* ---------- pages ---------- */
const pc = (v, d = 0) => (v * 100).toFixed(d) + "%", marketRow = (e, f) => $$("tbody tr", e).forEach((r, i) => { const m = Object.keys(S.markets)[i]; if (!m) return; r.classList.add("pick"); if (m === M) r.classList.add("on"); r.onclick = () => f(m) });
function pred() {
  const e = el(`<div class="page"><section id="a"><h2>${T("আজকের প্রেডিকশন, ৭টা USD market", "Prediction for today, 7 dollar markets")}</h2><p class="note">${T("প্রেডিকশন শুধু 1D-র জন্য: দিনের সবচেয়ে বেশি আর কম দামের মাঝখানটা কোথায় হবে। সারিতে চাপলে নিচে সেই market দেখাবে।", "The prediction is for the 1D candle only: where the middle between the high and the low of the day will be. Press a row to see that market below.")}</p></section></div>`);
  const t = el(table(["Market", T("সিগন্যাল", "Signal"), T("এখনকার দাম", "Price now"), T("দিনের প্রথম দাম", "First price"), T("প্রেডিকশন", "Prediction"), T("৮০% সীমা", "80% range"), T("প্রথম দাম থেকে (pips)", "From the first price (pips)")], Object.keys(S.markets).map(m => { const q = Q(m); return [`<b>USD/${m}</b>`, chip(q.side), fp(q.price, m), fp(q.first, m), `<b class="gold">${fp(q.centre, m)}</b>`, `${fp(q.lo, m)} – ${fp(q.hi, m)}`, pip((q.centre - q.first) / q.pip)] }), [1])); marketRow(t, m => { M = m; mem.set("market", m); useSignal(false); const y = $("main").scrollTop; draw(); $("main").scrollTop = y }); $("#a", e).append(t);
  const key = "track" + M, D = need(key, "track?m=" + M), b = el(`<section><h2>USD/${M}: ${T("আগামী ৫ ট্রেডিং দিন", "next 5 trading days")}</h2>${D ? `<div class="bar"><span class="key" style="--c:var(--fg)">${T("আসল মাঝের দাম", "Real midpoint")}</span><span class="key" style="--c:var(--gold)">${T("প্রেডিকশন ও ৮০% সীমা", "Prediction and 80% range")}</span></div>` : wait()}</section>`);
  if (D) { const past = D.past.slice(-40), f = Q().forecast, mid = past.map(r => (r.h + r.l) / 2), n = past.length, no = k => Array(k).fill(null), z = mid[n - 1];
    b.append(plot({...size(340), x: past.map(r => r.day).concat(f.map(r => r.day)), series: [{v: mid.concat(no(5)), c: "--fg"}, {v: no(n - 1).concat([z], f.map(r => r.v)), c: "--gold", dash: 1}], band: {lo: no(n - 1).concat([z], f.map(r => r.lo)), hi: no(n - 1).concat([z], f.map(r => r.hi))}, tip: i => i < n ? `${T("আসল", "Real")} ${fp(mid[i])}` : `<span class="gold">${fp(f[i - n].v)}</span><br>${fp(f[i - n].lo)} – ${fp(f[i - n].hi)}`}),
      el(table([T("দিন", "Day"), T("প্রেডিকশন", "Prediction"), T("৮০% সীমা", "80% range")], f.map(r => [ds(r.day), `<b class="gold">${fp(r.v)}</b>`, `${fp(r.lo)} – ${fp(r.hi)}`]))));
    const q = D.track.slice(-60), c = el(`<section><h2>USD/${M}: ${T("শেষ ৬০ দিনের প্রেডিকশন আর আসল", "prediction and reality, last 60 days")}</h2></section>`);
    c.append(plot({...size(300), x: q.map(r => r.day), band: {lo: q.map(r => r.low), hi: q.map(r => r.high)}, series: [{v: q.map(r => r.forecast), c: "--gold", dash: 1}, {v: q.map(r => r.actual), c: "--fg"}], tip: i => `${T("আসল", "Real")} ${fp(q[i].actual)}<br><span class="gold">${T("প্রেডিকশন", "Prediction")} ${fp(q[i].forecast)}</span>`})); e.append(b, c) }
  else e.append(b);
  return e;
}
function acc() {
  const A = need("acc", "accuracy"), G = need("sig", "signals"), R = need("res", "research"), name = m => m === "ALL" ? T("সব একসাথে", "All together") : `USD/${m}`;
  const e = el(`<div class="page"><section id="a"><h2>${T("শেষ ২৫০ দিনে প্রেডিকশন কতটা ঠিক ছিল", "How often the prediction was right, last 250 days")}</h2>${A ? numbers([[pc(A.at(-1).mid), T("মাঝের দামের দিক ঠিক, সব market", "direction of the midpoint right, all markets"), "gold"], [pc(A.at(-1).first), T("দিনের প্রথম দাম থেকে দিক ঠিক। ট্রেডে এটাই কাজে লাগে", "direction from the first price right. This is what counts for trading")], [pc(A.at(-1).inside), T("৮০% সীমার ভেতরে", "inside the 80% range")]]) : wait()}</section>
    <section><h2>${T("সিগন্যালের ফল, শেষ এক বছর", "Results of the signals, last year")}</h2><div><div class="seg" id="st">${Object.keys(STYLE).map(k => `<button data-k="${k}" aria-pressed="${k === style}">${T(...STYLE[k])}</button>`).join("")}</div></div><div id="g">${G ? "" : wait(T("ঘণ্টার দাম আনা হচ্ছে, এক মিনিট লাগতে পারে", "Loading hourly prices, this can take a minute"))}</div></section>
    <section><h2>${T("মডেল বানানোর সময়ের পরীক্ষা", "Tests made when the models were built")}</h2><div id="r">${R ? "" : wait()}</div></section></div>`);
  if (A) { const t = el(table(["Market", T("দিন", "Days"), T("মাঝের দামের দিক: মডেল", "Midpoint direction: model"), T("মাঝের দামের দিক: সহজ নিয়ম", "Midpoint direction: simple rule"), T("প্রথম দাম থেকে দিক", "Direction from the first price"), T("৮০% সীমার ভেতরে", "Inside the 80% range")], A.map(r => [name(r.m), num(r.days), `<b class="gold">${pc(r.mid)}</b>`, pc(r.simple), pc(r.first), pc(r.inside)]))); $("tbody tr:last-child", t).classList.add("all"); $("#a", e).append(t, el(`<p class="note">${T("সহজ নিয়ম: দিনের প্রথম দাম গতকালের মাঝের দামের উপরে থাকলে বলো “উপরে”। মডেল আর সহজ নিয়ম প্রায় সমান, কারণ দিন শুরুর আগেই দাম সরে থাকে। তাই প্রায় ৭৪% সংখ্যাটা থেকে সরাসরি লাভ আসে না।", "Simple rule: say “up” when the first price is above yesterday's midpoint. The model and the simple rule are about equal, because the price has already moved before the day starts. That is why the 74% or so does not turn into profit by itself.")}</p>`)) }
  if (G) { const L = Object.keys(G).map(m => ({m, v: G[m].map(r => r[style])})); const all = L.flatMap(r => r.v); const row = (m, v) => { const n = v.length, w = v.filter(r => r.pct > 0).length, s = v.reduce((a, r) => a + r.pct, 0); return [name(m), num(n), n ? pc(w / n) : "–", n ? `<span class="${cls(s)}">${sg(s / n, 3)}%</span>` : "–", `<span class="${cls(s)}">${sg(s, 1)}%</span>`] }, t = el(table(["Market", T("সিগন্যাল", "Signals"), T("জেতা", "Wins"), T("প্রতি ট্রেডে গড়", "Average per trade"), T("মোট, leverage ছাড়া", "Total, without leverage")], L.map(r => row(r.m, r.v)).concat([row("ALL", all)]))); $("tbody tr:last-child", t).classList.add("all");
    const days = [...new Set(L.flatMap(r => G[r.m].map(x => x.day)))].sort(), by = {}; for (const m in G) for (const x of G[m]) by[x.day] = (by[x.day] || 0) + x[style].pct; let c = 0; const q = days.map(d => c += by[d]); $("#g", e).append(t); if (days.length > 2) $("#g", e).append(plot({...size(230), x: days, series: [{v: q, c: "--focus"}], zero: 0, fmt: v => sg(v, 1) + "%", tip: i => `${sg(q[i], 2)}%`}));
    $("#g", e).append(el(`<p class="note">${T("আসল ঘণ্টার দামে: দিনের প্রথম দামে ঢুকে stop, target বা পরের দিনের শুরুতে বের, spread বাদে।", "At real hourly prices: enter at the first price of the day, leave at the stop, the target or the start of the next day, after the spread.")}</p>`)) }
  $("#st", e).onclick = v => { const b = v.target.closest("button"); if (b) { style = b.dataset.k; mem.set("style", style); useSignal(false); const y = $("main").scrollTop; draw(); $("main").scrollTop = y } };
  if (R) { const P = {"2022-2023": T("জানুয়ারি ২০২২ – মার্চ ২০২৩", "January 2022 – March 2023"), "2026": T("জুলাই – সেপ্টেম্বর ২০২৬", "July – September 2026")}, a = R.usd.filter(r => r.m === "ALL"), N = {rw_mid: "No change, midpoint", rw_last: "No change, last price", arima: "ARIMA", ols_gap: "Regression", lstm: "BiLSTM-attention", hybrid: "Hybrid", hybrid_news: "Hybrid + news", hybrid_gap: "Hybrid + gap", anchored: "Anchored hybrid (ours)", anchored_news: "Anchored + news"}, v = x => x == null ? "" : (x * 100).toFixed(1);
    const b = $("#r", e); b.style.display = "grid"; b.style.gap = "14px";
    b.append(el(`<p class="note">${T("সব USD market-এর মডেল, যে দিনগুলো শেখার সময় দেখেনি:", "Model for all dollar markets, on days it did not see while learning:")}</p>`), el(table([T("সময়", "Period"), T("প্রেডিকশন", "Predictions"), T("মাঝের দামের দিক", "Midpoint direction"), T("সহজ নিয়ম", "Simple rule"), T("প্রথম দাম থেকে দিক", "From the first price"), T("৮০% সীমা", "80% range"), T("“বেশি জেতা” ট্রেড: জেতা", "“More wins” trades: wins")], a.map(r => { const t = R.usd_trades.find(x => x.m === "ALL" && x.period === r.period && x.edge_costs === 1 && x.target === .2); return [P[r.period] || r.period, num(r.days), pc(r.midpoint, 1), pc(r.simple_rule, 1), pc(r.first_price, 1), pc(r.inside, 1), t ? `${pc(t.win)} (${num(t.trades)})` : ""] }))),
      el(`<p class="note">${T("এই ট্রেডগুলোর গড় লাভ শূন্যের আশেপাশে বা নিচে ছিল। তাই USD/EUR ছাড়া অন্য market-এর সিগন্যালকে পরীক্ষামূলক ধরুন।", "The average of these trades was around zero or below. So treat the signals of the markets other than USD/EUR as experimental.")}</p>`),
      el(`<div class="bar"><b>${T("থিসিস: USD/EUR, ৬৮৯ দিন। কত দিন পরের প্রেডিকশন", "Thesis: USD/EUR, 689 days. Days ahead")}</b><div class="seg" id="hz">${[1, 2, 3, 4, 5].map(h => `<button data-h="${h}" aria-pressed="${h === horizon}">${num(h)}</button>`).join("")}</div></div>`), el(table(["Model", "RMSE (pips)", "Direction vs midpoint (%)", "Direction vs last price (%)", "Inside 80% interval (%)"], R.horizon.filter(r => r.h === horizon).map(r => [r.model === "anchored" ? `<b class="gold">${N[r.model]}</b>` : N[r.model] || esc(r.model), r.rmse.toFixed(1), v(r.dir), v(r.dir_vs_last), v(r.cover)]))));
    $("#hz", e).onclick = x => { const q = x.target.closest("button"); if (q) { horizon = +q.dataset.h; const y = $("main").scrollTop; draw(); $("main").scrollTop = y } } }
  return e;
}
function journal() {
  const a = S.account, s = a.stats, e = el(`<div class="page"><section><h2>${T("আমার demo ট্রেডের হিসাব", "My demo trading record")}</h2>${numbers([[usds(s.total), T("মোট লাভ-লস", "total profit"), cls(s.total)], [usds(s.mean), T("প্রতি ট্রেডে গড়, এটাই আসল সংখ্যা", "average per trade, the number that counts"), cls(s.mean)], [s.n ? pc(s.wins / s.n) : "–", T(`জেতা, ${num(s.n)}টার মধ্যে ${num(s.wins)}টা`, `won, ${s.wins} of ${s.n}`)], [`${usds(s.avg_win)} / ${usds(s.avg_loss)}`, T("গড় জেতা / গড় হারা", "average win / average loss")], [s.factor ? s.factor.toFixed(2) : "–", T("Profit factor (১-এর বেশি ভালো)", "profit factor (above 1 is good)")], [s.drawdown.toFixed(1) + "%", T("সবচেয়ে বড় পতন", "largest drawdown")]])}</section><section id="b"><h2>${T("Balance", "Balance")}</h2></section>
    <section><h2>${T("সব ট্রেড", "All trades")}</h2>${a.history.length ? histTable(a.history) : `<p class="note">${T("এখনো কোনো ট্রেড নেই। “ট্রেড” পাতা থেকে শুরু করুন।", "No trades yet. Start on the Trade page.")}</p>`}<div><button class="ghost" id="csv" ${a.history.length ? "" : "disabled"}>${T("তালিকা নামান (CSV)", "Download the list (CSV)")}</button></div></section>
    <section><h2>${T("নতুন demo account", "New demo account")}</h2><div class="bar"><label class="bar">${T("শুরুর টাকা ($)", "Starting money ($)")} <input type="number" id="nb" min="100" max="1000000" step="100" value="${a.start}" style="width:130px"></label><span>Leverage</span><div class="seg" id="lv">${[10, 30, 50, 100, 200, 500].map(l => `<button data-g="${l}" aria-pressed="${l === a.leverage}">1:${l}</button>`).join("")}</div><button class="ghost" id="reset">${T("নতুন করে শুরু করুন", "Start again")}</button></div><p class="note">${T("যে টাকা আর leverage দিয়ে আসলে শুরু করতে চান সেটাই দিন, তাহলে demo-র ফল আসলের কাছাকাছি হবে। Leverage বেশি হলে ক্ষতিও বড় হয়।", "Use the money and leverage you would really start with, so that the demo is close to reality. Higher leverage also means larger losses.")}</p></section></div>`);
  if (a.history.length > 1) { const x = a.history.map(h => dk(h.closed).toISOString().slice(0, 10)), v = a.history.map(h => h.balance); $("#b", e).append(plot({...size(220), x, series: [{v, c: "--focus"}], zero: a.start, fmt: v => usd(v, 0), tip: i => usd(v[i])})) } else $("#b", e).append(el(`<p class="note">${T("দুটো ট্রেড শেষ হলে এখানে chart আসবে।", "A chart appears here after two finished trades.")}</p>`));
  $("#csv", e).onclick = () => { const k = ["closed", "opened", "m", "side", "usd", "entry", "exit", "why", "pips", "pnl", "balance", "signal", "note"]; save("demo_trades.csv", "﻿" + [k.join(",")].concat(a.history.map(r => k.map(x => x === "closed" || x === "opened" ? new Date(r[x]).toISOString() : x === "m" ? "USD/" + r.m : `"${String(r[x] ?? "").replace(/"/g, '""').replace(/^([=+@-])(?=\D)/, "'$1")}"`).join(","))).join("\n"), "text/csv") };
  let g = a.leverage, sure = false; $("#lv", e).onclick = v => { const b = v.target.closest("button"); if (b) { g = +b.dataset.g; $$("#lv button", e).forEach(x => x.setAttribute("aria-pressed", x === b)) } };
  $("#reset", e).onclick = async v => { if (!sure) { sure = true; v.target.textContent = T("সব ট্রেড মুছে যাবে। নিশ্চিত হলে আবার চাপুন", "All trades will be deleted. Press again to confirm"); return } try { const r = await api("reset", {balance: +$("#nb", e).value, leverage: g}); histN = 0; setAccount(r); draw(); toast(T("নতুন demo account তৈরি", "New demo account ready")) } catch (x) { toast(x.message) } };
  return e;
}
function save(name, text, type) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], {type})); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000) }
function tv(script, o) { const f = document.createElement("iframe"); f.className = "tv"; f.title = "TradingView"; f.srcdoc = `<body style="margin:0"><div class="tradingview-widget-container" style="height:470px"><div class="tradingview-widget-container__widget" style="height:470px"></div><script src="https://s3.tradingview.com/external-embedding/${script}" async>${JSON.stringify(o)}<\/script></div></body>`; return f }
function news() {
  const th = root.dataset.theme, e = el(`<div class="page"><section id="n1"><h2>${T("বড় খবরের সময়সূচি", "Schedule of important news")}</h2><p class="note">${T("সুদের হার, মূল্যস্ফীতি আর চাকরির খবরের সময় দাম হঠাৎ লাফ দেয়। তার ঠিক আগে নতুন ট্রেড না নেওয়াই ভালো।", "Prices can jump on news about interest rates, inflation and jobs. It is better not to open a trade just before it.")}</p></section><section id="n2"><h2>${T("TradingView-এর chart, দাম মেলানোর জন্য", "TradingView chart, to compare prices")}: USD/${M}</h2></section></div>`);
  $("#n1", e).append(tv("embed-widget-events.js", {width: "100%", height: 470, colorTheme: th, isTransparent: true, locale: "en", importanceFilter: "1", countryFilter: "us,eu,de,gb,jp,ch,ca,au,nz"})); $("#n2", e).append(tv("embed-widget-advanced-chart.js", {autosize: true, symbol: "FX_IDC:USD" + M, interval: "D", timezone: "Asia/Dhaka", theme: th, style: "1", locale: "en", hide_side_toolbar: true, allow_symbol_change: true})); return e;
}
function lab() {
  const R = need("res", "research"); if (!R) return el(`<div class="page">${wait()}</div>`);
  const e = el(`<div class="page"><section><h2>${T("জেতার হার আর লাভ এক জিনিস নয়", "Winning often and earning are not the same")}</h2><p class="note">${T("Take profit কাছে আর stop loss দূরে রাখলে বেশি ট্রেড জেতে, কিন্তু প্রতিটা লাভ ছোট আর প্রতিটা ক্ষতি বড় হয়। দুটো সরিয়ে দেখুন, মডেলের ১৬৯টা পুরোনো সিগন্যালে কী হতো।", "With a near take profit and a far stop loss more trades win, but each gain is small and each loss is large. Move the two and see what 169 past signals of the model would have done.")}</p><div class="two" id="sl"></div><label class="sl" style="max-width:486px"><span>${T("আপনার broker-এর খরচ", "Cost at your broker")}: <b id="vc"></b> <span class="dim">${T("প্রতি ট্রেডে (spread + commission)", "per trade (spread + commission)")}</span></span><input type="range" id="cost" min="0.5" max="4" step="0.5" value="${cost}"></label><div id="gr"></div></section>
    <section><h2>${T("মডেল কি ভাগ্যের চেয়ে ভালো?", "Is the model better than luck?")}</h2>${table([T("সময়", "Period"), T("ট্রেড", "Trades"), T("মডেল: জেতা", "Model: wins"), T("এলোমেলো দিক: জেতা", "Random side: wins"), T("মডেল: গড় (pips)", "Model: average (pips)"), T("এলোমেলো: গড় (pips)", "Random: average (pips)")], R.luck.filter(r => r.target === .2).map((r, i) => [[T("জানুয়ারি ২০২৪ – আগস্ট ২০২৬", "January 2024 – August 2026"), T("সেপ্টেম্বর – ডিসেম্বর ২০২৬ (নতুন দিন)", "September – December 2026 (new days)")][i], r.trades, Math.round(r.win * 100) + "%", Math.round(r.win_random * 100) + "%", pip(r.mean_pips), pip(r.mean_random)]))}
    <p class="note">${T("এলোমেলো দিকেও প্রায় ৭৩% জেতে, কারণ target কাছে। মডেল একটু ভালো। তবে এই target আর stop প্রথম সময়ের ফল দেখেই বাছা, আর সেপ্টেম্বর থেকে মডেল শুধু BUY বলেছে যখন ডলার বাড়ছিল। খরচ ১ pip-এর বদলে ৩ pip হলে গড় লাভ প্রায় থাকে না।", "A random side also wins about 73%, because the target is near. The model does slightly better. But this target and stop were picked after seeing the first period, and since September the model only said BUY while the dollar was rising. With a cost of 3 pips instead of 1 hardly any average gain is left.")}</p></section>
    <section><h2>${T("জনপ্রিয় কৌশল, আসল দামে পরীক্ষা", "Popular strategies, tested on real prices")}</h2>${table([T("কৌশল", "Strategy"), T("ট্রেড", "Trades"), T("জেতা", "Wins"), T("প্রতি ট্রেডে গড় (pips)", "Average per trade (pips)")], [...R.strategies].sort((a, b) => b.mean_test - a.mean_test).map(r => [r.strategy.startsWith("Buy USD") ? T("ECB fix-এর আগে ডলার কেনা (লন্ডন ৯টা থেকে ১টা)", "Buy dollars before the ECB fix (9:00 to 13:00 London)") : esc(r.strategy), r.n_test, Math.round(r.win_test * 100) + "%", pip(r.mean_test)]))}
    <p class="note">${T("ফল ২০২৪ থেকে ২০২৬-এর, ১ pip খরচ বাদে। Stop আর target বাছা হয়েছে ২০১০–২০১৮ থেকে। মোট ১,৫৬০টা নিয়মের মধ্যে একটাও তিনটা সময়েই ৭৫% জিতে লাভে থাকেনি। ১০০-র মতো তথ্য (সুদ, শেয়ারবাজার, বড় fund-এর অবস্থান, খবর) দিয়ে শেখানো আলাদা মডেলও target আগে না stop আগে, সেটা প্রায় কয়েন টসের মতোই বলেছে।", "Results for 2024 to 2026, after a cost of 1 pip. Stop and target were chosen on 2010–2018. Of 1,560 rules, none won 75% and stayed in profit in all three periods. A separate model with about 100 inputs (interest rates, stocks, positions of large funds, news) guessed whether the target or the stop comes first hardly better than a coin toss.")}</p></section></div>`);
  const Ts = [.1, .15, .2, .3, .5, .75], Ss = [.25, .5, .75, 1, 1.5], sl = $("#sl", e);
  sl.innerHTML = [["t", "Take profit", Ts, gridT], ["s", "Stop loss", Ss, gridS]].map(([k, n, v, c]) => `<label class="sl"><span>${n}: <b id="v${k}"></b> <span class="dim">${T("দিনের গড় ওঠানামার", "of the average daily range")}</span></span><input type="range" min="0" max="${v.length - 1}" value="${v.indexOf(c)}" data-k="${k}"></label>`).join("");
  const show = () => { const r = R.grid.find(r => r.target === gridT && r.stop === gridS), x = cost - 1, m = r.mean_pips - x, W = r.avg_win - x, Lo = r.avg_loss - x, be = -Lo / (W - Lo); $("#vc", e).textContent = cost + " pip"; $("#vt", e).textContent = gridT * 100 + "%"; $("#vs", e).textContent = gridS * 100 + "%"; $("#gr", e).innerHTML = numbers([[Math.round(r.win * 100) + "%", T("জেতা ট্রেড", "winning trades")], [Math.round(be * 100) + "%", T("অন্তত এত জিতলে সমান সমান", "wins needed to break even")], [sg(W) + " pips", T("জিতলে গড়", "average win"), cls(W)], [sg(Lo) + " pips", T("হারলে গড়", "average loss"), "down"], [sg(m, 1) + " pips", T(`প্রতি ট্রেডে গড় (৯৫% সীমা ${sg(r.lo - x, 1)} থেকে ${sg(r.hi - x, 1)})`, `average per trade (95% interval ${sg(r.lo - x, 1)} to ${sg(r.hi - x, 1)})`), cls(m)]]) };
  sl.oninput = v => { v.target.dataset.k === "t" ? gridT = Ts[v.target.value] : gridS = Ss[v.target.value]; show() }; $("#cost", e).oninput = v => { cost = +v.target.value; mem.set("cost", cost); show() }; show(); return e;
}
function learn() {
  const F = [[T("BUY আর SELL মানে কী?", "What do BUY and SELL mean?"), T("এখানে সব দাম “১ ডলারে কত”। BUY: ডলার শক্তিশালী হবে, দাম বাড়বে। SELL: ডলার দুর্বল হবে, দাম কমবে।", "Every price here says what 1 dollar costs. BUY: the dollar gets stronger and the price rises. SELL: the dollar gets weaker and the price falls.")],
    [T("Pip আর lot কী?", "What are pips and lots?"), T("Pip: দামের চতুর্থ দশমিক (JPY-তে দ্বিতীয়)। ১ lot = ১,০০,০০০ ডলার, ০.০১ lot = ১,০০০ ডলার।", "Pip: the fourth decimal of the price (the second for JPY). 1 lot = 100,000 dollars, 0.01 lot = 1,000 dollars.")],
    [T("Market, limit আর stop order?", "Market, limit and stop orders?"), T("Market: এখনকার দামে সাথে সাথে। Limit: আরও ভালো দামের অপেক্ষা। Stop: দাম একটা সীমা পার হলে ঢোকা।", "Market: at once, at the price now. Limit: wait for a better price. Stop: enter once the price passes a level.")],
    [T("Trailing stop কী?", "What is a trailing stop?"), T("দাম আপনার দিকে গেলে stop loss-ও পেছন পেছন এগোয়, কখনো পেছায় না।", "When the price moves your way the stop loss follows behind it. It never moves back.")],
    [T("Margin আর leverage কী?", "What are margin and leverage?"), T("1:30 leverage-এ ৩০,০০০ ডলারের ট্রেডে ১,০০০ ডলার আটকে থাকে, সেটাই margin। Margin level ৫০%-এর নিচে নামলে সবচেয়ে বড় ক্ষতির ট্রেডটা নিজে বন্ধ হয়।", "With 1:30 leverage a trade of 30,000 dollars locks up 1,000 dollars: the margin. When the margin level falls below 50%, the trade with the largest loss is closed.")],
    [T("প্রেডিকশন শুধু 1D-তে কেন?", "Why is the prediction only on 1D?"), T("মডেল দিনের দাম দিয়ে শিখেছে, তাই সে শুধু পুরো দিনের কথা বলতে পারে। ১ মিনিট বা ১ ঘণ্টার candle দেখা যাবে, কিন্তু সেগুলোর প্রেডিকশন নেই।", "The model learned from daily prices, so it can only speak about whole days. Candles of 1 minute or 1 hour are shown, but there is no prediction for them.")],
    [T("আসল টাকা আয় হবে?", "Can I earn real money with this?"), T("এখন পর্যন্ত প্রমাণ নেই। দিনের প্রথম দাম থেকে দিক ঠিক হয় প্রায় ৫১% দিনে। “Accuracy” আর “কৌশল” পাতায় সব সংখ্যা আছে।", "There is no proof of that so far. The direction from the first price is right on about 51% of days. All the numbers are on the Accuracy and Strategies pages.")]];
  const G = [[T("আমার আসল wallet কোথায়?", "Where is my real wallet?"), T("আসল টাকা থাকে আপনার broker বা exchange-এর account-এ, এই সাইটে না। উপরে যে balance দেখছেন সেটা demo। টাকা জমা আর তোলা broker-এর নিজের app থেকেই করতে হয়, তাই এখানে payment system লাগে না।", "Real money stays in your account at a broker or exchange, not on this site. The balance at the top is demo money. Deposits and withdrawals happen in the broker's own app, so no payment system is needed here.")],
    [T("আসল ট্রেড করতে কী লাগে?", "What does real trading need?"), T("লাইসেন্স আছে এমন broker-এ নিজের নামে account, পরিচয় যাচাই, আর আপনার দেশের আইনে অনুমতি। Order আপনি নিজে broker-এর app-এ বসান। নিচের ঘর থেকে সংখ্যাগুলো নিতে পারেন।", "An account in your own name at a licensed broker, an identity check, and permission under the law of your country. You place the order yourself in the broker's app. The numbers for it are in the box below.")],
    [T("Telegram-এ সিগন্যাল?", "Signals on Telegram?"), T("“telegram” folder-এর ছোট program প্রতিদিন সকালে ৭টা market-এর সিগন্যাল আপনার Telegram-এ পাঠাতে পারে। GitHub থেকে চললে কম্পিউটার বন্ধ থাকলেও আসবে। README-তে ধাপগুলো আছে।", "The small program in the “telegram” folder can send the signals of the 7 markets to your Telegram every morning. If GitHub runs it, they come even when your computer is off. The steps are in the README.")]];
  const q = Q(), o = order(), fl = q.flip, inv = x => fl ? 1 / x : x, dg = x => fl ? x.toFixed(4) : fp(x);
  const e = el(`<div class="page"><section><h2>${T("প্রতিদিন কী করবেন", "What to do every day")}</h2><ol>${[T("সকালে খুলুন: শীতে ৬টা থেকে ৯টা, গ্রীষ্মে ৫টা থেকে ৮টা। সোম থেকে শুক্র।", "Open it in the morning: 6 to 9 in winter, 5 to 8 in summer, Dhaka time. Monday to Friday."), T("বামের তালিকায় কোন market-এ BUY বা SELL আছে দেখুন, চাপ দিন।", "Look in the list on the left for markets with BUY or SELL and press one."), T("“সিগন্যাল দিয়ে order ভরুন” চাপুন, সংখ্যাগুলো দেখে demo order দিন।", "Press “Fill the order with this signal”, check the numbers and place the demo order."), T("ট্রেড stop, target বা দিন শেষে নিজে বন্ধ হবে।", "The trade closes by itself at the stop, the target or the end of the day."), T("অন্তত ১০০টা ট্রেড পরে “আমার ট্রেড” পাতায় প্রতি ট্রেডের গড় দেখুন।", "After at least 100 trades, look at the average per trade in the Journal.")].map(x => `<li>${x}</li>`).join("")}</ol></section>
    <section><h2>${T("আসল বাজারের সাথে সংযোগ", "Connecting to the real market")}</h2><div>${G.map(([x, y]) => `<details open><summary>${x}</summary><p>${y}</p></details>`).join("")}</div><p class="note">${T("Broker-এর app-এ লেখার মতো সংখ্যা (এখন ট্রেড পাতায় যা ভরা আছে):", "Numbers to type into a broker's app (what the Trade page holds now):")}</p><pre>${fl || "USD" + M}  ${(fl ? -tk.side : tk.side) > 0 ? "BUY" : "SELL"}\nEntry        ${dg(inv(o.e))}${o.sl ? `\nStop loss    ${dg(inv(o.sl))}` : ""}${o.tp ? `\nTake profit  ${dg(inv(o.tp))}` : ""}\nSize         ${(o.u * (fl ? o.e : 1) / 1e5).toFixed(2)} lot</pre>${fl ? `<p class="note">${T(`Broker-এ জোড়াটা উল্টো লেখা হয় (${fl}), তাই BUY আর SELL অদলবদল হয়েছে।`, `Brokers write this pair the other way round (${fl}), so BUY and SELL have changed places.`)}</p>` : ""}</section>
    <section><h2>${T("প্রশ্ন আর উত্তর", "Questions and answers")}</h2><div>${F.map(([x, y]) => `<details><summary>${x}</summary><p>${y}</p></details>`).join("")}</div></section>
    <section><h2>${T("ডেটা কোথা থেকে আসে", "Where the data comes from")}</h2>${table([T("কী", "What"), T("উৎস", "Source"), T("কখন বদলায়", "When it changes"), T("শেষবার", "Last time")], [[T("এখনকার দাম", "Current prices"), "Yahoo Finance", q.live ? T("সাথে সাথে", "at once") : T("প্রায় ১৫ সেকেন্ড পরপর", "about every 15 seconds"), hm(q.at)], [T("দিনের দাম, তেল, শেয়ার, ডলার index, সুদ", "Daily prices, oil, stocks, dollar index, interest"), "Yahoo Finance", T("১০ মিনিট পরপর", "every 10 minutes"), hm(S.fetched)], [T("সিগন্যাল আর প্রেডিকশন", "Signals and predictions"), T("আমাদের দুটো মডেল", "our two models"), T("দিনে একবার, সকালে", "once a day, in the morning"), ds(q.today)], [T("খবর", "News"), "TradingView", T("সাথে সাথে", "at once"), ""]], [1, 2])}
    <p class="note">${T(`USD/EUR-এর জন্য থিসিসের মডেল (${S.trained.thesis} পর্যন্ত ডেটায় শেখানো)। বাকি ৬টার জন্য একটা সাধারণ মডেল (${S.trained.usd} পর্যন্ত, ৭টা market-এর দামে শেখানো)। Demo-তে spread ধরা হয়, কিন্তু রাতের swap আর দাম পিছলে যাওয়া ধরা হয় না।`, `USD/EUR uses the thesis model (trained on data up to ${S.trained.thesis}). The other 6 use one common model (trained on the prices of the 7 markets up to ${S.trained.usd}). The demo counts the spread, but not overnight swap or slippage.`)}</p><div><button class="ghost" id="re">${T("এখনই সব আপডেট করুন", "Update everything now")}</button></div></section></div>`);
  $("#re", e).onclick = async v => { v.target.disabled = true; try { const s = await api("refresh", {}); s.got = Date.now(); S = s; for (const k in C) delete C[k]; toast(T("নতুন দাম এসেছে", "New prices loaded")) } catch (x) { toast(x.message) } draw() };
  return e;
}
const PAGES = {trade, pred, acc, journal, news, lab, learn};

draw(); loadState();
setInterval(() => { if (!document.hidden) loadState() }, 20000);
setInterval(tick, 2000);
setInterval(() => { for (const k in C) if (k !== "res") delete C[k] }, 18e5);
document.addEventListener("visibilitychange", () => { if (!document.hidden) loadState() });
let rs; addEventListener("resize", () => { clearTimeout(rs); rs = setTimeout(() => { if (S && !["trade", "news"].includes(view)) draw() }, 200) });
