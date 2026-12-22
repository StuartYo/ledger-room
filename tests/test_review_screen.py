"""What a key press on the review page does, and what the page says about a voucher.

The page's own scripts (web/static/i18n.js, agent_counts.js, app.js) run in node with a small stand-in for the
browser: elements only remember what is set on them, photos load or fail when the test says so, and nothing is sent.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "web" / "static"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

PAGE = r"""
const fs = require("fs"), vm = require("vm");
const els = new Map(), asked = [], images = [];
function el(tagName = "DIV") {
  const cls = new Set();
  return { tagName, style: {}, dataset: {}, hidden: false, innerHTML: "", textContent: "", attrs: {}, open: false,
    classList: { add: (c) => cls.add(c), remove: (c) => cls.delete(c), contains: (c) => cls.has(c),
      toggle: (c, on) => ((on ?? !cls.has(c)) ? cls.add(c) : cls.delete(c)) },
    querySelector: (s) => (s.startsWith("input[name=gd]") ? el("INPUT") : null), querySelectorAll: () => [], closest: () => null, addEventListener() {}, insertAdjacentHTML() {},
    appendChild() {}, scrollIntoView() {}, focus() {}, blur() {}, select() {},
    getBoundingClientRect: () => ({ left: 0, right: 0, top: 0, bottom: 0 }),
    setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; }, removeAttribute(k) { delete this.attrs[k]; },
    replaceWith(x) { for (const [k, v] of els) if (v === this) els.set(k, x); },
    showModal() { this.open = true; }, close(v) { this.open = false; this.returnValue = v ?? this.returnValue; this.onclose(); } };
}
class Image { constructor() { Object.assign(this, el("IMG"), { complete: false, naturalWidth: 0, naturalHeight: 0 }); images.push(this); } }
const document = { documentElement: {}, addEventListener() {}, createElement: el, createElementNS: el, body: el(),
  querySelector: (s) => { if (!/^#[\w-]+$/.test(s)) return null; if (!els.has(s)) els.set(s, el()); return els.get(s); }, querySelectorAll: () => [] };
const store = {};
const ctx = vm.createContext({ document, Image, AbortController, URL, Blob, console, navigator: { language: "zh-TW" }, location: {},
  localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; } },
  window: { innerWidth: 1366, innerHeight: 768, addEventListener() {} }, setTimeout: () => 0, clearTimeout() {}, requestAnimationFrame() {},
  fetch: (url) => { asked.push(url); return new Promise(() => {}); } });
for (const f of ["i18n.js", "agent_counts.js", "guess.js", "app.js"]) vm.runInContext(fs.readFileSync(process.argv[1] + "/" + f, "utf8"), ctx, { filename: f });
const page = (code) => vm.runInContext(code, ctx);
const S = page("S");
const key = (k, more = {}) => page("onKey")({ key: k, target: el("BODY"), preventDefault() {}, stopPropagation() {}, ...more });
const photo = () => document.querySelector("#viewImg");
const load = (im = photo()) => { Object.assign(im, { complete: true, naturalWidth: 800, naturalHeight: 1000 }); im.onload?.(); };
const fail = (im = photo()) => { im.complete = true; im.onerror?.(); };
const decided = () => Object.fromEntries(Object.entries(S.review.decisions).map(([k, v]) => [k, v.decision]));
const tick = () => new Promise((r) => setImmediate(r));
// vouchers: [id, rule ids or exceptions, fields]
function start(list, more = {}) {
  const docs = list.map(([id, , f]) => ({ doc_id: id, client_id: "C1", image: id, image_size: [800, 1000], provenance: {},
    fields: { doc_type: "triplicate_invoice", invoice_no: "AB12345678", date: "2026-09-05", net: 1000, tax: 50, total: 1050, items: [], ...f } }));
  const exceptions = list.flatMap(([id, exs]) => exs.map((e) => ({ doc_id: id, client_id: "C1", severity: "hold", evidence_fields: [], evidence: [],
    related_docs: [], citations: [], title: "", message: "", ...(typeof e === "string" ? { rule_id: e } : e) })));
  Object.assign(S, { set: "x", inbox: { synthetic: true, docs, clients: [{ id: "C1", name: "C1" }] }, me: { user: "amy", role: "admin" },
    runId: "x-20261101-000000-live", run: { docs, exceptions, summary: { n_docs: docs.length } },
    review: { decisions: {}, exports: [], status: {}, blocking: [] }, screen: "queue", page: "queue", ...more });
  page("renderAll()");
}
"""


def run(script):
    """The test's own script after PAGE; what it hands to out() comes back."""
    code = PAGE + "(async () => {" + script + "})().then((r) => { process.stdout.write(JSON.stringify(r)); process.exit(0); }, (e) => { console.error(e); process.exit(1); });"
    p = subprocess.run([NODE, "-e", code, str(STATIC)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


BAD_AMOUNTS = '["b", [{ rule_id: "AMOUNT_MISMATCH", evidence_fields: ["net", "tax", "total"] }], { net: 3040, tax: 1390, total: 4430 }]'


# ---- a voucher that needs the paper is never waved through ----

def test_enter_corrects_the_problem_field_when_the_paper_comes_first():
    r = run(r"""
      start([["a", [{ rule_id: "READ_REVIEW", evidence_fields: ["date"] }], {}], """ + BAD_AMOUNTS + r"""]);
      page("openDoc")("a", "todo"); load(); key("Enter");
      const first = { decided: decided(), editing: S.editing?.field };
      page("cancelEdit()"); page("openDoc")("b", "todo"); load(); key("Enter");
      return { first, second: { decided: decided(), editing: S.editing?.field }, buttons: document.querySelector("#viewDecide").innerHTML };""")
    assert r["first"] == {"decided": {}, "editing": "date"}
    assert r["second"] == {"decided": {}, "editing": "net"}
    assert "sugg" not in r["buttons"]                       # no key is outlined as the suggested one


def test_enter_takes_the_suggestion_when_there_is_one():
    r = run(r"""
      start([["a", ["DUP_CROSS_MONTH"], {}], ["b", ["OVER_LIMIT"], {}]]);
      page("openDoc")("a", "todo"); load(); key("Enter"); load(); key("Enter");
      return decided();""")
    assert r == {"a": "exclude", "b": "confirm"}


def test_the_demo_fill_leaves_vouchers_that_need_the_paper():
    r = run(r"""
      start([["a", ["DUP_CROSS_MONTH"], {}], """ + BAD_AMOUNTS + r""", ["c", ["OVER_LIMIT", "UBN_CHECKSUM"], {}], ["d", ["S19_NONDEDUCTIBLE"], {}]]);
      page("startDemo()"); const before = document.querySelector("#demoBar").innerHTML;
      page("demoFill()");
      return { decided: decided(), before, after: document.querySelector("#demoBar").innerHTML };""")
    assert r["decided"] == {"a": "exclude", "d": "nondeductible"}
    assert "其餘 2 張照建議決定，另外 2 張要看紙本" in r["before"]
    assert "剩下 2 張要看紙本" in r["after"] and 'id="demoFill"' not in r["after"]


def test_a_group_decision_leaves_them_out_too():
    r = run(r"""
      const ask = async (list, go) => {
        start(list, { group: true });
        const q = document.querySelector.bind(document);
        document.querySelector = (s) => (s === "#confirm input[name=gd]:checked" ? { value: "confirm" } : q(s));
        const k = page("groups()")[0].key, p = page("decideGroup")(k);
        const box = q("#confirm"), shown = box.open, body = q("#cfBody").innerHTML;
        if (shown) box.close(go);
        await p; document.querySelector = q;
        return { shown, body, decided: decided(), toast: q("#toast").innerHTML };
      };
      return [await ask([["a", ["OVER_LIMIT"], {}], ["c", ["OVER_LIMIT", "UBN_CHECKSUM"], {}]], "ok"), await ask([""" + BAD_AMOUNTS + r"""], "ok")];""")
    mixed, only = r
    assert mixed["decided"] == {"a": "confirm"} and "另外有 1 張要看紙本" in mixed["body"]
    assert only["shown"] is False and only["decided"] == {} and "一張一張看" in only["toast"]


def test_a_key_in_the_list_opens_the_voucher_instead_of_deciding_it_unseen():
    r = run(r"""
      start([["a", ["OVER_LIMIT"], {}]]);
      key("1");
      return { decided: decided(), screen: S.screen, doc: S.view?.docId };""")
    assert r == {"decided": {}, "screen": "review", "doc": "a"}


def test_amounts_that_do_not_add_up_are_asked_about_before_they_are_filed():
    r = run(r"""
      const press = async (k, answer) => {
        start([""" + BAD_AMOUNTS + r"""]); S.editing = null;
        page("openDoc")("b", "todo"); load(); key(k); await tick();
        const box = document.querySelector("#confirm"), asked = box.open, text = document.querySelector("#cfBody").innerHTML;
        if (asked) { box.close(answer); await tick(); }
        return { asked, text, decided: decided(), editing: S.editing?.field ?? null };
      };
      return [await press("1", "cancel"), await press("1", "ok"), await press("2", "ok"), await press("3", "")];""")
    back, go, nontax, leave = r
    assert back["asked"] and back["decided"] == {} and back["editing"] == "net"
    assert "稅額 1,390 不是銷售額 3,040 的 5%" in back["text"] and "確定照這個數字報稅" in back["text"]
    assert go["decided"] == {"b": "confirm"} and nontax["asked"] and nontax["decided"] == {"b": "nondeductible"}
    assert not leave["asked"] and leave["decided"] == {"b": "exclude"}      # not filed: nothing to ask


# ---- the photo and the fields are always the same voucher ----

def test_nothing_is_decided_before_the_photo_is_there():
    r = run(r"""
      start([["a", ["OVER_LIMIT"], {}], ["b", ["OVER_LIMIT"], {}]]);
      const all = () => { for (const k of ["1", "2", "3", "4", "Enter", "c"]) key(k); page("decideInViewer")("confirm"); return { decided: decided(), editing: S.editing }; };
      page("openDoc")("a", "todo");
      const waiting = all(), note = document.querySelector("#photoNote").innerHTML, hidden = document.querySelector("#paper").hidden;
      fail(); const failed = all(), failNote = document.querySelector("#photoNote").innerHTML;
      const broken = photo(); document.querySelector("#photoRetry").onclick(); const again = photo() !== broken;
      const retry = all(); load(); key("1");
      return { waiting, note, hidden, failed, failNote, again, retry, now: decided(), next: S.view.docId };""")
    for k in ("waiting", "failed", "retry"):
        assert r[k] == {"decided": {}, "editing": None}, k
    assert "照片載入中" in r["note"] and r["hidden"] is True
    assert "照片沒有載入" in r["failNote"] and "再試一次" in r["failNote"]
    assert r["again"] and r["now"] == {"a": "confirm"} and r["next"] == "b"


def test_the_photo_on_screen_is_never_the_previous_vouchers():
    r = run(r"""
      const ids = [...Array(20)].map((_, i) => "v" + i), seen = [];
      start(ids.map((id) => [id, ["OVER_LIMIT"], {}]));
      page("openDoc")("v0", "todo");
      for (let i = 0; i < 20; i++) {
        const doc = S.view.docId;
        seen.push([doc, photo().src, document.querySelector("#paper").hidden]);     // before it has loaded
        if (!photo().complete) load();
        seen.push([doc, photo().src, document.querySelector("#paper").hidden]);
        key("Enter");
      }
      return { seen, n: Object.keys(decided()).length, boxes: asked.filter((u) => u.includes("api/boxes")).length };""")
    assert r["n"] == 20
    assert all(src == f"img/{doc}" for doc, src, _ in r["seen"])
    assert all(hidden is False for _, _, hidden in r["seen"][1::2])
    assert r["boxes"] <= 1          # moving on fast does not queue up field boxes in front of the next photo


# ---- what the page says ----

def says(rule, fields="{}", more="{}", lang="zh"):
    return run(f"""S.lang = "{lang}"; const e = {{ rule_id: "{rule}", severity: "hold", evidence_fields: [], related_docs: [], ...{more} }};
      return page("ruleSays")(e, {{ net: 1000, tax: 50, total: 4500, date: "2026-09-05", invoice_period: "2026-07/2026-08", ...{fields} }}, S.lang, page("t"));""")


def test_the_reason_carries_the_figures_of_this_voucher():
    assert says("OVER_LIMIT", more='{ params: { category: "lodging", limit: 3600 } }')["line"] == "住宿 4,500 元，超過這家客戶設定的上限 3,600 元。"
    s19 = says("S19_NONDEDUCTIBLE", more='{ params: { category: "employee_benefit", keyword: "員工旅遊" } }')
    assert s19["line"] == "品名有「員工旅遊」，屬於員工福利，稅不能扣。"
    assert "NT$3,600" in says("OVER_LIMIT", more='{ params: { category: "lodging", limit: 3600 } }', lang="en")["line"]


def test_the_three_period_problems_have_their_own_words():
    v = {k: says("PERIOD_MISMATCH", more=f'{{ params: {{ kind: "{k}" }} }}') for k in ("early", "late", "label")}
    assert [v[k]["v"] for k in ("early", "late", "label")] == ["日期比這一期早", "日期比這一期晚", "發票印的月份和日期對不上"]
    assert v["label"]["line"] == "發票印的是 7–8 月，日期卻是 2026-09-05。"


def test_a_duplicate_without_a_shared_number_is_only_possible_and_not_suggested_away():
    ex = '{ severity: "warning", params: { match: "sale" }, related_docs: ["C1/2026-09/IMG_2.jpg"] }'
    assert says("DUP_CROSS_MONTH", more=ex)["v"] == "可能重複：同一家店、同一天、同樣金額"
    r = run(f"""const e = (m) => ({{ rule_id: "DUP_CROSS_MONTH", severity: "hold", evidence_fields: [], ...m }});
      return [page("suggestFor")([e({ex})]), page("suggestFor")([e({{}})])];""")
    assert r == [None, "exclude"]


def test_a_check_saved_before_the_figures_were_kept_uses_the_general_text():
    for rule in ("OVER_LIMIT", "S19_NONDEDUCTIBLE", "PERIOD_MISMATCH", "DUP_CROSS_MONTH"):
        for lang in ("zh", "en"):
            r = says(rule, lang=lang)
            assert r["v"] and r["check"] and "line" not in r and "undefined" not in json.dumps(r, ensure_ascii=False), rule


def test_receipt_lines_that_are_not_goods_and_simplified_characters_stay_off_the_page():
    r = run("""const items = [{ desc: "影印纸A4一箱" }, { desc: "交易序号833060750546" }, { desc: "共1件" }, { desc: "小計720" }, { desc: "已收訂金" },
        { desc: "備註" }, { desc: "現金袋", qty: 2, amount: 30 }];
      return page("goods")(items).map((i) => page("hant")(i.desc));""")
    assert r == ["影印紙A4一箱", "現金袋"]


def test_why_a_check_stopped_is_one_of_three_and_a_server_code_wins():
    r = run("""const k = page("runErrKind");
      return [k({ error: "clEnqueueNDRangeKernel, error code: -5 CL_OUT_OF_RESOURCES" }), k({ error: 'Could not open the file: "x/openvino_language_model.xml"' }),
        k({ error: "division by zero" }), k({ error: "x", error_code: "no_model" }), k({ error: "bad_alloc", error_code: "not_known_here" })];""")
    assert r == ["memory", "no_model", "other", "no_model", "memory"]


def test_every_text_the_page_asks_for_exists_in_both_languages():
    r = run("""const I = page("I18N"), ph = (s) => [...s.matchAll(/\\{(\\w+)\\}/g)].map((m) => m[1]).sort().join();
      return { zh: Object.keys(I.zh), en: Object.keys(I.en), differ: Object.keys(I.zh).filter((k) => ph(I.zh[k]) !== ph(I.en[k] ?? "")) };""")
    assert sorted(r["zh"]) == sorted(r["en"]) and r["differ"] == []
    app = (STATIC / "app.js").read_text(encoding="utf-8") + (STATIC / "agent_counts.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    asked = set(re.findall(r'\b(?:t|tr)\("(\w+)"', app)) | set(re.findall(r'data-i18n(?:-\w+)?="(\w+)"', html))
    assert {k for k in asked if not k.endswith("_")} <= set(r["zh"])


def test_the_counts_before_and_after_an_export_match_the_file():
    """export.py apply_review: a receipt or an unread voucher has no input line, whatever a person decides on it."""
    r = run(r"""
      start([["a", ["DUP_CROSS_MONTH"], {}], ["b", ["OVER_LIMIT"], {}], ["c", ["OVER_LIMIT"], {}], ["d", ["READ_FAILED"], {}], ["e", [], {}], ["f", ["DUP_CROSS_MONTH"], {}]]);
      S.run.docs[3].read_failed = true;
      S.review.status = { a: "HOLD", b: "NOT_IN_FILE", c: "NOT_IN_FILE", d: "HOLD", e: "READY", f: "HOLD" };
      S.review.decisions = Object.fromEntries(Object.entries({ a: "confirm", b: "confirm", c: "nondeductible", d: "confirm", f: "nondeductible" }).map(([k, v]) => [k, { decision: v }]));
      return page("exportCounts()");""")
    assert r == {"ready": 3, "nonded": 1, "exclude": 0, "defer": 0, "notin": 3, "hold": 0}


def test_english_after_the_number_one():
    r = run(r"""
      S.lang = "en";
      return [page("t")("ovMust", { n: 1 }), page("t")("ovMust", { n: 21 }), page("t")("gdGo", { n: 1 }), page("t")("expLocked", { n: 1 }),
              page("t")("confirmRunBody", { n: 1, m: 1 })];""")
    assert r[:3] == ["1 needs your decision", "21 need your decision", "Decide 1 voucher"]
    assert r[3].startswith("1 still needs your decision.")
    assert r[4].startswith("This reads <b>1</b> voucher (1 client).")


def test_an_amount_that_was_not_read_is_not_taken_for_zero():
    r = run(r"""
      const bad = [{ rule_id: "AMOUNT_MISMATCH", evidence_fields: ["net", "tax"] }];
      start([["a", bad, { net: null, tax: null, total: 3622 }], ["b", bad, { net: 1000, tax: null, total: 1050 }], ["c", bad, { net: 1000, tax: 80, total: null }]]);
      const says = (id) => page("says")({ ...S.run.exceptions.find((e) => e.doc_id === id) });
      const out = { a: [says("a").v, says("a").line], b: says("b").line, c: says("c").line };
      page("openDoc")("b", "todo"); load(); key("Enter");
      return { ...out, opens: S.editing?.field };""")
    assert r == {"a": ["有金額沒讀到", "銷售額和稅額沒讀到，照紙本填上。"], "b": "稅額沒讀到，照紙本填上。",
                 "c": "稅額 80 不是銷售額 1,000 的 5%。", "opens": "tax"}
