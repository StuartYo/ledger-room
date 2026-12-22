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
    appendChild() {}, scrollIntoView() {}, focus() {}, blur() {}, select() {}, click() {}, remove() {},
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


def test_every_text_the_page_asks_for_exists_in_both_languages():
    r = run("""const I = page("I18N"), ph = (s) => [...s.matchAll(/\\{(\\w+)\\}/g)].map((m) => m[1]).sort().join();
      return { zh: Object.keys(I.zh), en: Object.keys(I.en), differ: Object.keys(I.zh).filter((k) => ph(I.zh[k]) !== ph(I.en[k] ?? "")) };""")
    assert sorted(r["zh"]) == sorted(r["en"]) and r["differ"] == []
    app = (STATIC / "app.js").read_text(encoding="utf-8") + (STATIC / "agent_counts.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    asked = set(re.findall(r'\b(?:t|tr)\("(\w+)"', app)) | set(re.findall(r'data-i18n(?:-\w+)?="(\w+)"', html))
    assert {k for k in asked if not k.endswith("_")} <= set(r["zh"])


def test_the_counts_before_and_after_an_export_match_the_file():
    """export.py apply_review: a receipt has no input line, and a voucher with a field missing stays on hold, whatever a
    person decides on it."""
    r = run(r"""
      start([["a", ["DUP_CROSS_MONTH"], {}], ["b", ["OVER_LIMIT"], {}], ["c", ["OVER_LIMIT"], {}], ["d", ["READ_FAILED"], {}], ["e", [], {}], ["f", ["DUP_CROSS_MONTH"], {}], ["g", ["S19_NONDEDUCTIBLE"], {}], ["h", ["S19_NONDEDUCTIBLE"], {}],
        ["i", ["S19_NONDEDUCTIBLE"], {}], ["C1/platform/AB1", ["DUP_PRIOR_FILING"], {}], ["C1/platform/AB2", ["DUP_PRIOR_FILING"], {}]]);
      S.review.missing = { d: ["doc_type", "date"] };
      S.review.status = { a: "HOLD", b: "NOT_IN_FILE", c: "NOT_IN_FILE", d: "HOLD", e: "READY", f: "HOLD", g: "READY", h: "READY", i: "READY", "C1/platform/AB1": "HOLD", "C1/platform/AB2": "HOLD" };
      S.review.decisions = Object.fromEntries(Object.entries({ a: "confirm", b: "confirm", c: "nondeductible", d: "confirm", f: "nondeductible", h: "confirm", i: "confirm", "C1/platform/AB2": "confirm" }).map(([k, v]) => [k, { decision: v, art19: k === "h" || undefined }]));
      return page("exportCounts()");""")
    assert r == {"ready": 6, "nonded": 3, "exclude": 0, "defer": 0, "notin": 2, "plat": 1, "hold": 2}


def test_english_after_the_number_one():
    r = run(r"""
      S.lang = "en";
      return [page("t")("ovMust", { n: 1 }), page("t")("ovMust", { n: 21 }), page("t")("gdGo", { n: 1 }), page("t")("expLocked", { n: 1 }),
              page("t")("confirmRunBody", { n: 1, m: 1 })];""")
    assert r[:3] == ["1 needs your decision", "21 need your decision", "Decide 1 voucher"]
    assert r[3].startswith("1 still needs your decision.")
    assert r[4].startswith("This checks <b>1</b> voucher (1 client).")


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


# ---- a voucher with a field missing cannot be filed: say which, and open it ----

FIELDS = r"""
const rows = () => document.querySelector("#viewFields").innerHTML.split("<tr").slice(1).map((x) => x.replace(/<svg.*?<\/svg>/gs, "").replace(/^[^>]*>/, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim());
"""


def test_filing_with_a_field_missing_opens_the_first_of_them():
    r = run(FIELDS + r"""
      const press = async (missing, fields, k) => {
        start([["a", ["OVER_LIMIT"], fields]]); S.editing = null; S.review.missing = { a: missing };
        page("renderAll()"); page("openDoc")("a", "todo"); load();
        const seen = { hint: document.querySelector("#viewEx").innerHTML, buttons: document.querySelector("#viewDecide").innerHTML, rows: rows() };
        key(k); await tick();
        return { ...seen, decided: decided(), field: S.editing?.field ?? null, err: S.editing?.err ?? null };
      };
      return [await press(["date", "seller_ubn"], { date: null, seller_ubn: null }, "1"), await press(["date"], { date: null }, "2"),
        await press(["tax_type"], { tax: 0 }, "1"), await press(["date"], { date: null }, "3"), await press(["date"], { date: null }, "Enter")];""")
    file, nontax, zero, out, enter = r
    assert file["decided"] == {} and file["field"] == "date"
    assert "日期、賣方統一編號" in file["err"] and "照紙本補上才能報" in file["err"]
    assert "sugg" not in file["buttons"]                    # nothing to suggest while a field is missing
    marked = [x for x in file["rows"] if "還缺這一格" in x]
    assert len(marked) == 2 and marked[0].startswith("日期") and marked[1].startswith("賣方統一編號")
    assert file["rows"][:2] == marked                       # what is missing comes first
    assert "照紙本填上，才能放進申報檔" in file["hint"]
    assert nontax["decided"] == {} and nontax["field"] == "date"
    assert zero["decided"] == {} and zero["field"] == "tax" and "稅額是 0，還不能放進申報檔" in zero["err"]
    assert out["decided"] == {"a": "exclude"}               # not filed: nothing has to be filled in
    assert enter["decided"] == {} and enter["field"] == "date"


def test_a_refusal_from_the_server_goes_back_to_the_voucher_and_opens_the_field():
    """Another person cleared a field in the meantime: this page still thought nothing was missing."""
    r = run(r"""
      start([["a", ["OVER_LIMIT"], {}], ["b", ["OVER_LIMIT"], {}]]);
      const after = { ...S.review, decisions: {}, missing: { a: ["date"] } };
      ctx.fetch = async (url, o) => (o?.method === "POST"
        ? { ok: false, status: 409, json: async () => ({ error: "still missing: date", missing: ["date"], code: "missing_fields" }) }
        : url.startsWith("api/review") ? { ok: true, status: 200, json: async () => after } : new Promise(() => {}));
      S.run.docs[0].fields.date = null;
      page("openDoc")("a", "todo"); load(); key("1");
      for (let i = 0; i < 20; i++) await tick();
      const back = { doc: S.view.docId, decided: decided(), outbox: S.outbox.length };
      load();
      return { ...back, field: S.editing?.field, err: S.editing?.err };""")
    assert r["doc"] == "a" and r["decided"] == {} and r["outbox"] == 0
    assert r["field"] == "date" and "日期" in r["err"]


def test_a_group_decision_to_file_leaves_out_a_voucher_with_a_field_missing():
    r = run(r"""
      start([["a", ["DUP_CROSS_MONTH"], {}], ["b", ["DUP_CROSS_MONTH"], {}]], { group: true });
      S.review.missing = { b: ["date"] }; page("renderAll()");
      const q = document.querySelector.bind(document), pick = async (v) => {
        document.querySelector = (s) => (s === "#confirm input[name=gd]:checked" ? { value: v } : q(s));
        const p = page("decideGroup")(page("groups()")[0].key); q("#confirm").close("ok"); await p;
        document.querySelector = q; return { decided: decided(), toast: q("#toast").innerHTML };
      };
      const file = await pick("confirm"); page("undoLast()"); S.review.decisions = {}; page("renderAll()");
      return [file, await pick("exclude")];""")
    file, out = r
    assert file["decided"] == {"a": "confirm"} and "1 張要一張一張看" in file["toast"]
    assert out["decided"] == {"a": "exclude", "b": "exclude"}


# ---- the voucher type ----

def test_the_type_is_the_tickets_own_and_can_be_corrected():
    r = run(FIELDS + r"""
      start([["a", ["OVER_LIMIT"], { doc_type: "receipt", invoice_no: null }]]);
      S.run.docs[0].tax_voucher_kind = "transport_ticket"; S.runGen = 9; page("renderAll()");
      const list = document.querySelector("#queueBody").innerHTML + [...els].map(([k, v]) => k + v.innerHTML).join("");
      page("openDoc")("a", "todo"); load();
      const meta = document.querySelector("#viewMeta").textContent, row = rows().find((x) => x.startsWith("類型"));
      page("startEdit")("doc_type");
      const form = document.querySelector("#viewFields").innerHTML, was = S.editing.value;
      const sent = [];
      ctx.fetch = async (url, o) => { sent.push(JSON.parse(o.body)); return { ok: false, status: 400, json: async () => ({ error: "x", code: "voucher_no" }) }; };
      await page("saveField")("invoice_no", "123456789012");
      return { list: list.includes("交通票"), meta, row, was, form, sent, err: S.editing.err };""")
    assert r["list"] and r["meta"].startswith("交通票") and r["row"] == "類型 交通票"
    assert r["was"] == "transport_ticket" and "<select" in r["form"]
    assert 'value="transport_ticket" selected' in r["form"] and r["form"].count("<option") == 6 and "海關代徵營業稅繳納證" in r["form"]
    assert "票號最多 10 個" in r["err"]


UNREAD = r"""
const unread = (reason, missing, fields = {}) => {
  start([["a", [{ rule_id: "READ_REVIEW", reason, message: "This file could not be read" }], {}]]);
  const d = S.run.docs[0]; d.fields = fields; d.read_failed = { reason, detail: "" }; S.review.missing = { a: missing };
  S.runGen = (S.runGen || 0) + 1; page("renderAll()"); page("openDoc")("a", "todo");
};
const NEED = ["doc_type", "invoice_no", "date", "seller_ubn", "buyer_ubn", "net", "tax", "total"];
"""


def test_a_voucher_nobody_could_read_can_be_typed_in_the_type_first():
    r = run(FIELDS + UNREAD + r"""
      unread("damaged", NEED);
      fail();                                               // the photo of a damaged file never comes
      const note = document.querySelector("#photoNote").innerHTML, wait = document.querySelector("#viewDecide").classList.contains("wait");
      const out = { why: document.querySelector("#viewEx").innerHTML, rows: rows(), note, wait };
      key("Enter"); out.first = S.editing?.field ?? null;
      // the type is saved: the next field that is missing opens by itself
      const d = S.run.docs[0];
      ctx.fetch = async (url, o) => ({ ok: true, status: 200, json: async () => (o?.method === "POST" ? { ok: true, changed: true, value: "receipt" }
        : url.startsWith("api/result") ? { ...S.run, docs: [{ ...d, fields: { doc_type: "receipt" } }] } : { ...S.review, missing: { a: ["date", "total"] } }) });
      await page("saveField")("doc_type", "receipt");
      return { ...out, next: S.editing?.field ?? null };""")
    assert "這張讀不到" in r["why"] and "檔案壞了，或還沒複製完" in r["why"]
    assert [x.split(" ")[0] for x in r["rows"]] == ["類型", "發票號碼", "日期", "賣方統一編號", "買方統一編號", "銷售額", "稅額", "總計"]
    assert all("還缺這一格" in x for x in r["rows"])
    assert "照手上的紙本" in r["note"] and r["wait"] is False
    assert r["first"] == "doc_type" and r["next"] == "date"


def test_an_unread_voucher_without_a_known_reason_still_says_so_in_words():
    r = run(UNREAD + r"""
      unread("read_error", NEED); const why = document.querySelector("#viewEx").innerHTML;
      return { why };""")
    assert "這張讀不到" in r["why"] and "read_error" not in r["why"] and "unreadWhy_" not in r["why"]


# ---- reasons that were said too generally ----

def test_a_tax_id_that_fails_its_check_digit_says_so_on_a_read_review():
    """The rule engine's own exception, so the page keeps recognising it when that sentence changes."""
    from datetime import date

    from ledger_room.rules import Doc, run_rules
    d = Doc("a", "C1", "2026-09", doc_type="triplicate_invoice", invoice_no="AB12345678", date=date(2026, 9, 5), seller_ubn="12345678",
            buyer_ubn="04595257", net=1000, tax=50, total=1050, uncertain={"seller_ubn": "one source"})
    exs = [e.to_dict() for e in run_rules([d], {"C1": {"id": "C1", "ubn": "04595257", "period": ["2026-09-01", "2026-10-31"]}}) if e.rule_id == "READ_REVIEW"]
    assert len(exs) == 1
    for lang, verdict, no in (("zh", "統一編號可能不對", "賣方統一編號 12345678"), ("en", "Tax ID may be wrong", "Seller tax ID 12345678")):
        r = says("READ_REVIEW", fields='{ seller_ubn: "12345678" }', more=json.dumps(exs[0]), lang=lang)
        assert r["v"] == verdict and no in r["line"], r
    assert "先問記帳士" in says("READ_REVIEW", fields='{ seller_ubn: "12345678" }', more=json.dumps(exs[0]))["check"]
    assert says("READ_REVIEW", more='{ evidence_fields: ["date"], message: "Date read from one source only" }')["v"] == "有欄位要對照紙本"


def test_a_receipt_a_person_typed_in_is_not_called_no_receipt():
    """A receipt needs only its date and total (export.NEEDS); the rules then hold it because nothing says who issued it."""
    from datetime import date

    from ledger_room.rules import Doc, run_rules
    d = Doc("a", "C1", "2026-09", doc_type="receipt", date=date(2026, 9, 5), total=1200)
    exs = [e.to_dict() for e in run_rules([d], {"C1": {"id": "C1", "ubn": "04595257", "period": ["2026-09-01", "2026-10-31"]}}) if e.rule_id == "NOT_A_VOUCHER"]
    assert len(exs) == 1
    r = says("NOT_A_VOUCHER", fields='{ doc_type: "receipt" }', more=json.dumps(exs[0]))
    assert r["v"] == "收據上沒有賣方統一編號" and "填上" in r["check"] and "這張不報" in r["check"]
    assert says("NOT_A_VOUCHER", fields="{ doc_type: null }", more=json.dumps(exs[0]))["v"] == "不是發票，也不是收據"


def test_an_earlier_export_is_not_called_a_filing():
    filed, exported = says("DUP_PRIOR_FILING"), says("DUP_PRIOR_FILING", more='{ exported_at: "2026-11-02T03:04:05+00:00" }')
    for r in (filed, exported):
        assert r["v"] == "以前報過或匯出過"
        assert "真的報過" in r["check"] and "這張不報" in r["check"] and "照這樣報" in r["check"]
    assert "line" not in filed and "2026-11-02" in exported["line"] and "不一定真的報了" in exported["line"]


SLOW_SERVER = r"""
const asks = [];        // every request waits here until the test answers it
ctx.fetch = (url) => new Promise((done) => asks.push({ url, done }));
const RUNS = ["alpha-20261101-000000-live"];
const doc = { doc_id: "H1", client_id: "H", image: "H1", provenance: {}, fields: {} };
const body = (url) => {
  const set = new URLSearchParams(url.split("?")[1]).get("set");
  if (url.startsWith("api/inbox?")) return { set, synthetic: false, docs: set === "alpha" ? [doc] : [], clients: [{ id: set, name: set }] };
  if (url === "api/runs") return RUNS;
  if (url.startsWith("api/result")) return { run_id: RUNS[0], docs: [doc], exceptions: [], summary: { n_docs: 1 } };
  if (url.startsWith("api/review")) return { decisions: {}, exports: [], status: {}, blocking: [] };
  return { active: null, interrupted: [] };
};
const answer = async (pick = () => true) => { for (let k = 0; k < 12; k++) { for (const a of asks.splice(0)) pick(a) ? a.done({ ok: true, status: 200, json: async () => body(a.url) }) : asks.push(a); await tick(); } };
S.me = { user: "amy", role: "admin" };
S.boxes = [{ set: "alpha" }, { set: "beta" }];
const seen = () => ({ set: S.set, inbox: S.inbox?.set, run: S.runId, docs: S.run?.docs.length ?? 0, job: S.job?.id ?? null });
"""


@pytest.mark.parametrize("held", ["api/inbox?set=alpha", "api/runs", "api/result", "api/review", "api/jobs?set=alpha"])
def test_a_slow_answer_for_one_company_never_lands_under_the_next(held):
    """Found on a fresh install: the first inbox was still loading when another was picked, and its 51 vouchers were
    listed under the new company's name."""
    r = run(SLOW_SERVER + 'const held = ' + json.dumps(held) + r""";
      page('loadInbox("alpha")');
      await answer((a) => !a.url.startsWith(held));       // stuck at this request
      const stuck = asks.splice(0);
      page('loadInbox("beta")'); await answer();
      asks.push(...stuck); await answer();                 // the late answer comes in last
      return { stuck: stuck.length, ...seen() };""")
    assert r == {"stuck": r["stuck"], "set": "beta", "inbox": "beta", "run": None, "docs": 0, "job": None}
    assert r["stuck"]


def test_a_check_running_for_one_company_is_not_shown_under_the_next():
    r = run(SLOW_SERVER + r"""
      page('loadInbox("alpha")'); await answer();
      page('followJob({ id: "7", set: "alpha", live: true, status: "reading", i: 3, n: 9 })');
      const before = seen().job;
      page('loadInbox("beta")'); await answer();
      return { before, ...seen() };""")
    assert r["before"] == "7" and r["job"] is None and r["inbox"] == "beta"


def test_leaving_the_game_while_it_loads_does_not_bring_it_back():
    r = run(SLOW_SERVER + r"""
      S.boxes = [{ set: "demo" }, { set: "beta" }]; RUNS.push("demo-20261101-000000-sample");
      page('loadInbox("beta")'); await answer();
      page("startGuess()"); await answer((a) => !a.url.startsWith("api/result"));
      page("leaveGuess()"); await answer();
      return { screen: S.screen, demo: !!S.demo, ...seen() };""")
    assert r["screen"] == "queue" and r["set"] == r["inbox"] == "beta" and not r["demo"]


def test_the_figures_of_the_lines_are_shown_only_when_they_add_up():
    r = run(r"""
      const items = [{ desc: "六角板手組", qty: 2, amount: 820 }, { desc: "電鑽鑽頭", qty: 2, amount: 640 }], bad = [{ desc: "六角板手組", qty: 1, amount: 100 }, { desc: "電鑽鑽頭", amount: null }];
      const show = (i, f) => page("showVal")("items", i, f);
      return [show(items, { net: 1390, total: 1460 }), show(items, { net: 1390, total: 4460 }), show(bad, { net: 95, total: 100 }), show("紅酒; 起司")];""")
    assert r == ["六角板手組 × 2 NT$820；電鑽鑽頭 × 2 NT$640", "六角板手組；電鑽鑽頭", "六角板手組；電鑽鑽頭", "紅酒；起司"]


# ---- what a key press may put into the tax file ----

PRESS = r"""
const press = async (exs, fields, k, go) => {
  start([["a", exs, fields], ["b", ["OVER_LIMIT"], {}]]); page("openDoc")("a", "todo"); load();
  const box = document.querySelector("#confirm"); box.open = false;
  key(k); await tick();
  const said = box.open && { title: document.querySelector("#cfTitle").textContent, body: document.querySelector("#cfBody").innerHTML };
  if (box.open) box.close(go); await tick();
  return { said, decided: decided(), art19: S.review.decisions.a?.art19, sent: S.outbox.map((o) => [o.doc_id, o.decision, o.art19]) };
};
"""


def test_claiming_a_doubtful_tax_asks_what_it_was_for_and_sends_the_answer():
    r = run(PRESS + r"""
      const wine = [{ rule_id: "S19_NONDEDUCTIBLE", severity: "warning", params: { category: "entertainment", keyword: "紅酒" } }];
      return [await press(wine, {}, "1", "ok"), await press(wine, {}, "1", "cancel"), await press(wine, {}, "2", "ok")];""")
    yes, back, no_tax = r
    assert yes["said"]["title"] == "這張的稅，確定可以扣？" and "紅酒" in yes["said"]["body"] and "請客、送禮" in yes["said"]["body"]
    assert yes["decided"] == {"a": "confirm"} and yes["art19"] is True and yes["sent"][-1] == ["a", "confirm", True]
    assert back["said"] and back["decided"] == {}
    assert not no_tax["said"] and no_tax["decided"] == {"a": "nondeductible"}


def test_a_tax_id_that_cannot_exist_is_asked_about_before_it_is_filed():
    r = run(PRESS + r"""
      const bad = [{ rule_id: "UBN_CHECKSUM", evidence_fields: ["seller_ubn"] }], f = { seller_ubn: "04595258" };
      return [await press(bad, f, "1", "ok"), await press(bad, f, "1", "cancel"), await press(bad, f, "4", "ok")];""")
    assert "04595258" in r[0]["said"]["body"] and r[0]["decided"] == {"a": "confirm"}
    assert r[1]["decided"] == {} and not r[2]["said"] and r[2]["decided"] == {"a": "defer"}


def test_the_tax_question_is_the_headline_not_the_field_to_compare():
    r = run(r"""
      const compare = { rule_id: "READ_REVIEW", severity: "review", evidence_fields: ["invoice_no"] };
      start([["a", [compare, { rule_id: "S19_NONDEDUCTIBLE", severity: "warning" }], {}], ["b", [compare, "DUP_CROSS_MONTH"], {}], ["c", [compare], {}]],
        {});
      S.review.blocking = ["READ_REVIEW", "DUP_CROSS_MONTH"]; page("renderAll()");
      const m = page("itemMap()");
      return ["a", "b", "c"].map((k) => [m.get(k).primary.rule_id, page("reasonOf")(m.get(k))]);""")
    assert [x[0] for x in r] == ["S19_NONDEDUCTIBLE", "DUP_CROSS_MONTH", "READ_REVIEW"]
    assert r[2][1] == "發票號碼要對照紙本"               # half of the list used to say the same words


def test_the_reason_fits_what_is_wrong_with_this_voucher():
    assert says("AMOUNT_MISMATCH", "{ net: 1000, tax: 80, total: 1080 }")["v"] == "稅額不是 5%"
    assert says("AMOUNT_MISMATCH", "{ net: 1000, tax: 50, total: 1500 }")["v"] == "金額加總對不起來"
    none, other = says("BUYER_NOT_CLIENT", "{ buyer_ubn: null }"), says("BUYER_NOT_CLIENT", '{ buyer_ubn: "00501503" }')
    assert none["v"] == "沒有買方統一編號" and "不能扣稅" in none["check"]
    assert other["v"] == "買方不是這家客戶" and "這張不報" in other["check"]
    far = says("TRANSPORT_TICKET", more='{ params: { kind: "air_or_sea" } }')
    assert "國內線" in far["check"] and "沒有稅" in far["why"]
    assert "超過十年" in says("PERIOD_MISMATCH", '{ date: "2015-03-02" }', '{ params: { kind: "old" } }')["v"]
    repair = says("S19_NONDEDUCTIBLE", more='{ params: { category: "passenger_car", keyword: "小客車", repair: true } }')
    assert "修理費的稅可以扣" in repair["line"]
    r = run("""const e = (rule_id, m) => [{ rule_id, severity: "medium", evidence_fields: [], ...m }];
      return [page("suggestFor")(e("BUYER_NOT_CLIENT"), {}), page("suggestFor")(e("BUYER_NOT_CLIENT"), { buyer_ubn: "00501503" }),
        page("suggestFor")(e("PERIOD_MISMATCH", { params: { kind: "late" } }), {}), page("suggestFor")(e("PERIOD_MISMATCH", { params: { kind: "old" } }), {}),
        page("suggestFor")(e("TRANSPORT_TICKET", { severity: "hold", params: { kind: "air_or_sea" } }), {})];""")
    assert r == ["nondeductible", "exclude", "defer", None, None]


def test_what_no_decision_can_file_says_so_in_the_field_it_is_about():
    r = run(r"""
      const press = async (missing) => {
        start([["a", ["OVER_LIMIT"], {}]]); S.editing = null; S.review.missing = { a: missing };
        page("renderAll()"); page("openDoc")("a", "todo"); load(); key("1"); await tick();
        return { decided: decided(), field: S.editing?.field, err: S.editing?.err };
      };
      return [await press(["period"]), await press(["void"])];""")
    assert r[0]["decided"] == {} and r[0]["field"] == "date" and "留到下期" in r[0]["err"]
    assert r[1]["decided"] == {} and r[1]["field"] == "invoice_no" and "作廢" in r[1]["err"]


def test_the_demo_never_tells_people_to_correct_a_field_and_asks_before_it_ends():
    r = run(r"""
      start([["a", [{ rule_id: "READ_REVIEW", severity: "review", evidence_fields: ["date"] }], {}], ["b", ["OVER_LIMIT"], {}]]);
      page("startDemo()"); page("openDoc")("a", "todo"); load();
      const hint = document.querySelector("#viewEx").innerHTML, fields = document.querySelector("#viewFields").innerHTML;
      page("closeReview()"); page("openDoc")("b", "todo"); load(); key("1"); await tick();
      const box = document.querySelector("#confirm"), p = page("endDemo()"); await tick();
      const asked = box.open && document.querySelector("#cfBody").innerHTML; box.close("cancel"); await p;
      return { hint, fields, asked, still: !!S.demo, kept: decided() };""")
    assert "示範模式不能改字" in r["hint"] and "data-f=" not in r["fields"]
    assert "1 個決定不會留下" in r["asked"] and r["still"] and r["kept"] == {"b": "confirm"}


def test_the_buttons_say_what_they_do_to_an_expense_and_to_a_platform_line():
    r = run(r"""
      start([["a", ["BUYER_NOT_CLIENT"], {}]]); S.review.status = { a: "NOT_IN_FILE" }; page("renderAll()");
      const it = page("itemMap()").get("a");
      return [page("decisionSub")(it, "nondeductible"), page("decisionSub")({ einv: true }, "exclude"), page("decisionSub")({ status: "READY" }, "confirm")];""")
    assert r[:2] == ["當費用，不進申報檔", "從平台檔案拿掉"] and r[2] not in r[:2]


def test_several_fields_to_compare_are_one_line():
    r = run(r"""
      const c = (x) => ({ rule_id: "READ_REVIEW", severity: "review", evidence_fields: [x] });
      start([["a", [{ rule_id: "BUYER_PRESUMED", evidence_fields: ["buyer_ubn"] }, c("total"), c("date"), c("buyer_ubn")], {}], ["b", [c("total"), c("date")], {}]]);
      const at = (id) => { page("openDoc")(id, "todo"); load(); return document.querySelector("#viewEx").innerHTML.replace(/<[^>]+>/g, " "); };
      return [at("a"), at("b")];""")
    assert r[0].count("另外") == 1 and "總計、日期" in r[0] and "買方統一編號讀不到" in r[0]
    assert "另外" not in r[1] and "總計、日期要對照紙本" in r[1]
