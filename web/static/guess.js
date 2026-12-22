"use strict";
// Guess first, then see the answer: three questions on the synthetic sample inbox data/demo. It opens the page on a
// show table (python -m web.server --booth) and is one click away on the overview of a sample inbox.
// QUIZ is plain JSON because tests/test_booth.py reads it: the test checks each answer against eval/expected_demo.json
// and against what the rules say today. "view" is the part of each photo on show, [left, top, width] in fractions of
// the photo: a whole invoice in a third of a laptop screen cannot be read by someone standing a metre away.
const QUIZ = [
  {"key": "Wine", "rule": "S19_NONDEDUCTIBLE", "field": "items", "answer": "D03/2026-09/IMG_7868.jpg",
   "view": {"D05/2026-09/IMG_7237.jpg": [0.04, 0.42, 0.68], "D03/2026-09/IMG_7868.jpg": [0.06, 0.41, 0.68],
            "D05/2026-10/IMG_4310.jpg": [0.02, 0.42, 0.68]}},
  {"key": "Late", "rule": "PERIOD_MISMATCH", "field": "date", "answer": "D04/2026-10/IMG_1378.jpg",
   "view": {"D02/2026-09/IMG_8278.jpg": [0.51, 0.04, 0.46], "D01/2026-09/IMG_7965.jpg": [0.51, 0.04, 0.46],
            "D04/2026-10/IMG_1378.jpg": [0.51, 0.04, 0.46]}},
  {"key": "Ubn", "rule": "UBN_CHECKSUM", "field": "seller_ubn", "answer": "D03/2026-10/IMG_5514.jpg", "compare": true,
   "view": {"D03/2026-10/IMG_5514.jpg": [0.09, 0.03, 0.76], "D01/2026-09/IMG_8169.jpg": [0.09, 0.03, 0.76]}}
];
const GUESS_SET = "demo", GUESS_IDLE_MS = 60000;
// picks: one entry per question answered, the number picked or -1 for "show me"; ready: photos and frames are loaded
const G = { i: 0, picks: [], ready: false, failed: false, back: null, img: {}, box: {}, idle: null };
const guessDocs = (q) => Object.keys(q.view);
const guessBooth = () => !!S.me?.booth;
const canGuess = () => !guessBooth() && !!S.inbox?.synthetic && !!S.run && S.boxes.some((b) => b.set === GUESS_SET);

async function startGuess() {
  const mine = G.start = {};           // left before the photos were in: nothing below may bring the game back
  Object.assign(G, { back: S.set, ready: false, failed: false });
  S.screen = "guess";
  try {
    await loadInbox(GUESS_SET);
    if (G.start !== mine) return;
    if (!canDemo()) throw new Error("no finished check of " + GUESS_SET);
    startDemo();        // whatever is decided after the game stays in this tab
    await Promise.all(QUIZ.flatMap(guessDocs).map(async (d) => {
      const m = new Image();
      m.src = `img/${GUESS_SET}/clients/${d}`; m.alt = "";
      await m.decode();
      G.img[d] = m;     // the element itself goes on screen later, so nothing is fetched again while someone plays
    }));
    if (G.start !== mine) return;
    for (const q of QUIZ) for (const d of q.compare ? guessDocs(q) : [q.answer]) {
      G.box[d] = (await j(`api/boxes?run=${encodeURIComponent(S.runId)}&doc=${encodeURIComponent(d)}`)).boxes[q.field];
      if (!G.box[d]) throw new Error("no frame for " + d);
    }
    if (G.start !== mine) return;
    G.ready = true;
  } catch (e) { if (G.start !== mine) return; G.failed = true; }
  resetGuess();
}
// the next visitor: the first question, no decisions, every list back to how it opens
function resetGuess() {
  if ($("#confirm").open) $("#confirm").close("cancel");
  closePops();
  Object.assign(G, { i: 0, picks: [] });
  Object.assign(S, { screen: "guess", page: "queue", view: null, editing: null, client: "ALL", q: "", qtab: "todo", group: false, focus: 0, allFields: false });
  S.collapsed.clear(); $("#search").value = "";
  restartDemo();
  $("#toast").hidden = true;
}
async function leaveGuess() {
  G.start = null;
  S.screen = "queue";
  await loadInbox(G.back || GUESS_SET);
  go("queue");
}
function guessPick(n) { if (G.ready && G.i < QUIZ.length && G.picks[G.i] == null) { G.picks[G.i] = n; drawGuess(); $("#gsNext").focus(); } }
function guessNext() { if (G.picks[G.i] != null) { G.i++; drawGuess(); } }
const guessRight = (k) => guessDocs(QUIZ[k])[G.picks[k]] === QUIZ[k].answer;

// true when the key was for the game (or, on a show table, for the next visitor)
function guessKey(e) {
  if (e.key === "Escape" && guessBooth()) { e.preventDefault(); resetGuess(); return true; }
  if (S.screen !== "guess") return false;
  if (e.key === "Escape") { leaveGuess(); return true; }
  if (e.repeat || !G.ready) return true;
  const n = +e.key - 1;
  if (G.i < QUIZ.length && guessDocs(QUIZ[G.i])[n]) guessPick(n);
  else if (e.key === "Enter" && e.target.tagName !== "BUTTON") { e.preventDefault(); G.i < QUIZ.length ? guessNext() : go("queue"); }
  return true;
}

// ---------- a show table (--booth): straight into the game, and back to it when the visitor walks away ----------
async function startBooth() {
  document.body.classList.add("booth");
  S.outbox = [];                          // decisions waiting from normal use stay stored, and are not sent from here
  const wake = () => { clearTimeout(G.idle); G.idle = setTimeout(resetGuess, GUESS_IDLE_MS); };
  ["pointerdown", "pointermove", "wheel", "keydown"].forEach((ev) => document.addEventListener(ev, wake, { capture: true, passive: true }));
  // a law link would open a tab over the game, with no way back for a visitor (and there may be no network)
  document.addEventListener("click", (e) => { if (e.target.closest?.("a[target=_blank]")) e.preventDefault(); }, true);
  await startGuess();
}

// ---------- drawing ----------
function drawGuess() {
  const el = $("#v-guess");
  document.title = "Ledger Room";
  const top = (pos) => `<header class="gs-top"><img src="static/brand/ledger-room.svg" alt="" width="28" height="28"><b>Ledger Room</b><span>${esc(t("gWhat"))}</span>
      <span class="gs-syn">${esc(t("gSynth"))}</span><span class="sp"></span>${pos}${btn("gsExit", t(guessBooth() ? "gNextOne" : "gExit"), "ghost", "", "", "Esc")}</header>`;
  const wire = () => { $("#gsExit").onclick = guessBooth() ? resetGuess : leaveGuess; };
  if (!G.ready) {
    el.innerHTML = top("") + `<div class="gs-wait"><p role="status">${esc(t(G.failed ? "gFail" : "gWait"))}</p>${G.failed ? btn("gsRetry", t("gRetry"), "primary") : ""}</div>`;
    wire(); $("#gsRetry") && ($("#gsRetry").onclick = startGuess);
    return;
  }
  if (G.i >= QUIZ.length) { el.innerHTML = top("") + guessEnd(); wire(); wireEnd(); return; }
  const q = QUIZ[G.i], docs = guessDocs(q), pick = G.picks[G.i], done = pick != null, ans = docs.indexOf(q.answer);
  const card = (d, n) => {
    const [x, y, w] = q.view[d];
    const cls = !done ? "" : n === ans ? "ans" : q.compare ? "" : "other";
    const tag = !done ? t("gCard", { n: n + 1 }) : n === ans ? t(n === pick ? "gYoursRight" : "gThis") : n === pick ? t("gYours") : t("gCard", { n: n + 1 });
    return `<button class="gs-card ${cls}" data-n="${n}" ${done ? "disabled" : ""} aria-label="${esc(tag)}">
      <span class="gs-win"><span class="gs-photo" data-doc="${esc(d)}" style="width:${100 / w}%;left:${-100 * x / w}%;--up:${-100 * y}%">${done && G.box[d] ? guessRing(d, n === ans) : ""}</span></span>
      <span class="gs-num">${kbd(String(n + 1))}${esc(tag)}</span></button>`;
  };
  el.innerHTML = top(`<span class="gs-pos">${esc(t("gPos", { i: G.i + 1, n: QUIZ.length }))}</span>`) +
    `<div class="gs-ask"><p>${esc(t("g" + q.key + "Lead"))}</p><h1>${esc(t("g" + q.key + "Ask"))}</h1></div>
    <div class="gs-cards ${docs.length === 2 ? "two" : ""} ${done ? "done" : ""}">${docs.map(card).join("")}</div>
    <footer class="gs-foot ${done ? "done" : ""}">${done
      ? `<canvas class="gs-crop" data-doc="${esc(q.answer)}" aria-hidden="true"></canvas>
         <div class="grow" role="status"><div class="gs-verdict">${esc((pick === ans ? t("gRight") : t("gWrong", { n: ans + 1 })) + (S.lang === "zh" ? "" : " ") + t("g" + q.key + "V"))}</div><p>${esc(t("g" + q.key + "Why"))}</p></div>
         ${btn("gsNext", t(G.i + 1 < QUIZ.length ? "gNext" : "gSeeEnd"), "primary", "", "", "Enter")}`
      : `<span class="gs-how">${esc(t("gHow"))}${docs.map((_, n) => kbd(String(n + 1))).join("")}</span><span class="sp"></span>${btn("gsSkip", t("gSkip"), "ghost")}`}</footer>`;
  $$(".gs-photo", el).forEach((p) => p.prepend(G.img[p.dataset.doc]));
  $$(".gs-crop", el).forEach(guessCrop);
  $$(".gs-card", el).forEach((b) => (b.onclick = () => guessPick(+b.dataset.n)));
  $("#gsSkip") && ($("#gsSkip").onclick = () => guessPick(-1));
  $("#gsNext") && ($("#gsNext").onclick = guessNext);
  wire();
}
// the result: the three mistakes again, then the whole period as one strip, counted from this check
function guessEnd() {
  const its = items(), n = S.inbox.docs.length, must = its.filter((it) => it.must).length, look = its.length - must, ok = n - its.length;
  const mine = (k) => (G.picks[k] === -1 ? t("gYouSkipped") : guessRight(k) ? t("gYouRight") : t("gYouPicked", { n: G.picks[k] + 1 }));
  const cells = [["m", must], ["w", look], ["", ok]];
  const lg = (cls, c, key) => `<span><i class="sw ${cls}"></i><b>${c}</b>${esc(t(key))}</span>`;
  return `<div class="gs-ask end"><h1>${esc(t("gEndTitle", { k: QUIZ.filter((_, k) => guessRight(k)).length, n: QUIZ.length }))}</h1><p>${esc(t("gEndLine", { n: QUIZ.length }))}</p></div>
    <ol class="gs-recap">${QUIZ.map((q, k) => `<li><canvas class="gs-crop wide" data-doc="${esc(q.answer)}" aria-hidden="true"></canvas><b>${esc(t("g" + q.key + "Short"))}</b><span>${esc(mine(k))}</span></li>`).join("")}</ol>
    <div class="gs-all"><p>${esc(t("gEndAll", { n }))}</p>
      <div class="cells" style="grid-template-columns:repeat(${n},1fr)">${cells.map(([c, k]) => `<i class="${c}"></i>`.repeat(k)).join("")}</div>
      <div class="legend">${lg("m", must, "gEndMust")}${lg("w", look, "gEndLook")}${lg("", ok, "gEndOk")}</div></div>
    <footer class="gs-foot"><span class="sp"></span>${btn("gsAgain", t(guessBooth() ? "gNextOne" : "gAgain"), "ghost")}${btn("gsSee", t("gSee", { n }), "primary", "", "", "Enter")}</footer>`;
}
function wireEnd() {
  $$("#v-guess .gs-crop").forEach(guessCrop);
  $("#gsAgain").onclick = resetGuess;
  $("#gsSee").onclick = () => go("queue");
  $("#gsSee").focus();
}
const guessQuad = ({ quad, box: [x0, y0, x1, y1] }) => quad || [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
function guessRing(d, main) {
  const m = G.img[d];
  return `<svg class="${main ? "main" : ""}" viewBox="0 0 ${m.naturalWidth} ${m.naturalHeight}" aria-hidden="true"><polygon points="${guessQuad(G.box[d]).join(" ")}" vector-effect="non-scaling-stroke"/></svg>`;
}
// the framed value, enlarged from the photo already in memory: alone beside the answer, and with its frame and the
// lines around it on the last screen
function guessCrop(c) {
  const m = G.img[c.dataset.doc], b = G.box[c.dataset.doc], [x0, y0, x1, y1] = b.box, r = 2, around = c.classList.contains("wide");
  const W = (c.width = c.clientWidth * r), H = (c.height = c.clientHeight * r), fit = around ? 0.7 : 1;
  const s = Math.min(W * fit / (x1 - x0), H * fit / (y1 - y0)), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const g = c.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.setTransform(s, 0, 0, s, W / 2 - cx * s, H / 2 - cy * s);
  if (!around) return g.drawImage(m, x0, y0, x1 - x0, y1 - y0, x0, y0, x1 - x0, y1 - y0);
  g.drawImage(m, 0, 0);
  g.strokeStyle = getComputedStyle(c).getPropertyValue("--hue");
  g.lineWidth = 4 * r / s;
  g.stroke(new Path2D(`M${guessQuad(b).join("L")}Z`));
}
