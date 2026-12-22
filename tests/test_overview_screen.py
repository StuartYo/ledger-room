"""What the overview says about files, settings, the model and a running check, and which buttons it offers.
Same stand-in browser as tests/test_review_screen.py; answer() below plays the server."""
import json

import pytest

from tests.test_review_screen import NODE, run

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

SETUP = r"""
const html = (s) => document.querySelector(s).innerHTML;
const text = (s) => html(s).replace(/<svg.*?<\/svg>/gs, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const title = () => document.querySelector("#ovTitle").textContent;
const button = (s, id) => (html(s).match(new RegExp(`<button[^>]*id="${id}"[^>]*>`)) || [null])[0];
// the server: {"path": answer}; an answer {status, body} above 299 is a refusal. sent: what was posted
const sent = [];
function answer(map) {
  ctx.setTimeout = (f) => { setImmediate(f); return 1; };
  ctx.fetch = async (url, opt) => {
    if (opt?.method === "POST") sent.push([url, JSON.parse(opt.body)]);
    let a = map[url.split("?")[0]];
    if (typeof a === "function") a = a(url, opt);
    if (a === undefined) return new Promise(() => {});
    const bad = a?.status > 299 && a.body;
    return { ok: !bad, status: bad ? a.status : 200, json: async () => (bad ? a.body : a) };
  };
}
const settle = async (n = 30) => { for (let k = 0; k < n; k++) await tick(); };
// an inbox nobody has checked yet
function box(more = {}, state = {}) {
  start([]);
  Object.assign(S, { run: null, runId: null, inbox: { synthetic: false, docs: [], unread: [], problems: [], clients: [{ id: "C1", name: "C1" }], ...more }, ...state });
  page("renderAll()");
}
const DOC = { doc_id: "C1/2026-09/a.jpg", client_id: "C1", image: "x/clients/C1/2026-09/a.jpg" };
"""


def ui(script):
    return run(SETUP + script)


# ---------- files nobody can read ----------
def test_unread_files_are_listed_before_the_check_with_what_to_do():
    r = ui("""
      box({ docs: [DOC], unread: [{ file: "clients/C1/2026-09/old.zip", reason: "type" }, { file: "clients/C1/2026-09/b.pdf", reason: "password", doc_id: "C1/2026-09/b.pdf" }] });
      return { notes: text("#ovNotes"), head: title(), run: button("#ovBtns", "runBtn") };""")
    assert "有 2 個檔案讀不到，請先處理" in r["notes"]
    zip_, pdf = r["notes"].split("clients/C1/2026-09/b.pdf")
    assert "clients/C1/2026-09/old.zip" in zip_ and "不是圖片或 PDF" in zip_ and "壓縮檔要先解開" in zip_ and "不會出現在檢查結果裡" in zip_
    assert "PDF 有密碼" in pdf and "另存一份沒有密碼的 PDF" in pdf and "檢查後會列在「待決定」" in pdf
    assert r["head"] == "這一期還沒檢查" and "disabled" not in r["run"]


def test_more_than_five_unread_files_open_on_request():
    r = ui("""
      box({ docs: [DOC], unread: Array.from({ length: 8 }, (_, k) => ({ file: `f${k}.zip`, reason: "place" })) });
      const count = () => [...html("#ovNotes").matchAll(/f\\d\\.zip/g)].length, out = [count(), text("#ovNotes").includes("還有 3 個")];
      document.querySelector("#unreadAll").onclick();
      return [...out, count(), text("#ovNotes").includes("還有 3 個")];""")
    assert r == [5, True, 8, False]


def test_after_a_check_the_unread_list_is_one_line_until_opened():
    r = ui("""
      start([["C1/2026-09/a.jpg", [], {}]]);
      S.inbox.unread = [{ file: "x.zip", reason: "type" }];
      page("renderAll()");
      const out = [text("#ovNotes").includes("有 1 個檔案讀不到"), html("#ovNotes").includes("x.zip")];
      document.querySelector("#unreadOpen").onclick();
      return [...out, html("#ovNotes").includes("x.zip"), text("#checks").includes("有 1 個檔案讀不到")];""")
    assert r == [True, False, True, True]


def test_the_empty_page_is_for_an_inbox_without_any_file():
    r = ui("""
      box(); const none = [title(), text("#ovSub")];
      box({ unread: [{ file: "a.zip", reason: "type" }] });
      return { none, some: title(), notes: text("#ovNotes") };""")
    assert r["none"][0] == "這裡還沒有單據" and all(x in r["none"][1] for x in ("JPG", "HEIC", "PDF"))
    assert r["some"] != "這裡還沒有單據" and "a.zip" in r["notes"]


def test_no_text_still_says_only_jpg_and_png_can_be_read():
    r = run("""return Object.values(page("I18N")).flatMap((l) => Object.values(l)).filter((s) => /只能讀 JPG|Only JPG and PNG|JPG 或 PNG|JPG or PNG/.test(s));""")
    assert r == []


# ---------- the inbox's settings ----------
@pytest.mark.parametrize("lang,want", [("zh", "第 4 行最後多了一個逗號"), ("en", "line 4 ends with one comma too many")])
def test_a_broken_setting_is_shown_and_no_check_can_start(lang, want):
    r = ui(f"""
      S.lang = "{lang}";
      box({{ problems: [{{ file: "data/x/clients.json", zh: "data/x/clients.json：第 4 行最後多了一個逗號，把那個逗號刪掉。", en: "data/x/clients.json: line 4 ends with one comma too many; delete that comma." }}] }});
      return {{ notes: text("#ovNotes"), run: button("#ovBtns", "runBtn"), t: [page("t")("boxBadTitle"), page("t")("boxBadSub")] }};""")
    assert want in r["notes"] and all(x in r["notes"] for x in r["t"])
    assert "disabled" in r["run"]


def test_a_setting_broken_after_a_check_does_not_hide_the_check():
    """The server lists no vouchers while clients.json is broken; the finished check is still there to decide on."""
    r = ui("""
      start([["a", ["OVER_LIMIT"], {}]]);
      Object.assign(S.inbox, { docs: [], clients: [], unread: [{ file: "a.zip", reason: "type" }], problems: [{ file: "f", zh: "少了逗號", en: "a comma is missing" }] });
      page("renderAll()");
      return { title: title(), run: button("#ovBtns", "runBtn"), review: !!button("#ovBtns", "reviewBtn"), checks: text("#checks"), notes: text("#ovNotes"), clients: text("#clients"), all: (page("go")("documents"), text("#docGrid") + text("#docsSub")) };""")
    assert r["all"] == "這個收件匣的設定要先修正"
    assert "/ 1" in r["clients"] and ("建議看一下" in r["title"] or "要你決定" in r["title"])
    assert "disabled" in r["run"] and r["review"] and "少了逗號" in r["notes"] and "還沒有讀得到的單據" not in r["checks"]


# ---------- the folder ----------
def test_the_folder_button_only_shows_where_the_server_can_open_it():
    r = ui("""
      const unread = [{ file: "a.zip", reason: "type" }], see = () => [!!button("#ovBtns", "openFolder"), !!button("#ovNotes", "openFolder2")];
      const out = [];
      box(); out.push(see());
      S.me.open_folder = true;
      page("renderAll()"); out.push(see());
      S.inbox.unread = unread; page("renderAll()"); out.push(see());
      answer({ "api/open-folder": { ok: true } });
      document.querySelector("#openFolder2").onclick(); await settle();
      return { out, sent };""")
    assert r == {"out": [[False, False], [True, False], [False, True]], "sent": [["api/open-folder", {"set": "x"}]]}


# ---------- file names ----------
def test_file_names_with_special_characters_are_encoded_in_every_address():
    r = ui("""
      const id = "C1/2026-09/100% #1?.jpg", image = "x/clients/" + id;
      start([[id, [{ rule_id: "DUP_CROSS_MONTH", related_docs: [id], evidence: [{ field: "tax", value: 5, crop: "runs/r#1/crops/a b.png" }] }], {}]]);
      S.run.docs[0].image = S.inbox.docs[0].image = image;
      page("go")("documents");
      const grid = html("#docGrid");
      page("openDoc")(id, "todo");
      S.job = { status: "reading", i: 1, n: 2, doc_id: id }; S.screen = "queue";
      page("renderOverview()");
      return { grid, photo: photo().src, link: document.querySelector("#zOrig").href, why: html("#viewEx"), job: html("#periodCard") };""")
    want = "img/x/clients/C1/2026-09/100%25%20%231%3F.jpg"
    assert want in r["grid"] and r["photo"] == want and r["link"] == want and want in r["job"]
    assert want in r["why"] and "out/runs/r%231/crops/a%20b.png" in r["why"]


def test_a_page_of_a_pdf_says_which_page_it_is():
    r = ui("""
      const id = "C1/2026-09/scan.pdf 第2頁";
      start([[id, ["DUP_CROSS_MONTH"], {}]]);
      S.inbox.docs = [{ ...S.inbox.docs[0], page: 2, pages: 3 }];
      const bar = document.querySelector("#viewFile");
      const file = () => { page("openDoc")(id, "todo"); const f = document.querySelector("#viewFile").textContent; page("go")("documents"); return [f, text("#docGrid")]; };
      const zh = file(), tip = bar.title; S.lang = "en";
      return [zh, file(), tip];""")
    (zh, zgrid), (en, egrid), tip = r
    assert zh.startswith("scan.pdf") and tip.startswith("C1/2026-09/scan.pdf")       # the bar is narrow: the page number stays in view
    assert "scan.pdf" in zh and "第 2 頁，共 3 頁" in zh and "第2頁" not in zh and "第 2 頁，共 3 頁" in zgrid
    assert "scan.pdf" in en and "page 2 of 3" in en and "第2頁" not in en and "page 2 of 3" in egrid


# ---------- the model ----------
def test_the_model_note_counts_the_seconds_and_goes_away_by_itself():
    r = ui("""
      box({ docs: [DOC] });
      const seen = [], states = [["loading", 12.3], ["loading", 13.4], ["ready", 40]];
      answer({ "api/status": () => { seen.push(text("#ovModel")); const [state, elapsed_s] = states.shift(); return { model_state: { state, elapsed_s } }; } });
      await page("status()"); seen.shift(); await settle();
      return { seen, end: text("#ovModel"), run: button("#ovBtns", "runBtn"), left: states.length };""")
    assert "已經過 12 秒" in r["seen"][0] and "已經過 13 秒" in r["seen"][1]
    assert r["end"] == "" and r["left"] == 0 and "disabled" not in r["run"]


@pytest.mark.parametrize("state,runs", [("no_model", False), ("failed", True)])
def test_a_missing_model_is_said_before_the_button_is_pressed(state, runs):
    r = ui(f"""
      const say = {{ model_state: {{ state: "{state}", error: "找不到模型，執行這一行", error_en: "No model: run this line" }} }};
      box({{ docs: [DOC] }}, {{ status: say }});
      const zh = text("#ovModel"), run = button("#ovBtns", "runBtn"), head = page("t")({{ no_model: "mdlNone", failed: "mdlFailed" }}["{state}"]);
      S.lang = "en"; page("renderAll()");
      const en = text("#ovModel");
      S.demo = true; page("renderAll()"); const demo = text("#ovModel");
      S.demo = false; S.me.booth = true; page("renderAll()");
      return {{ zh, en, run, head, demo, booth: text("#ovModel") }};""")
    assert r["head"] in r["zh"] and "找不到模型，執行這一行" in r["zh"] and "No model: run this line" in r["en"]
    assert ("disabled" not in r["run"]) is runs
    assert r["demo"] == "" and r["booth"] == ""


# ---------- a running check ----------
def test_stop_waits_for_the_voucher_in_hand_and_the_check_can_go_on_later():
    r = ui("""
      box({ docs: [DOC] });
      const job = { id: "J", set: "x", live: true, status: "reading", i: 3, n: 10, n_to_read: 10 };
      const old = { run_id: "x-20261223-100000-aaaa-live", i: 4, n: 10, n_done: 4, status: "stopped" };
      let stopped = false, polls = 0, stopping, again;
      answer({ "api/stop": () => { stopped = true; return { ...job, stopping: "amy" }; },
        "api/job/J": () => {
          if (stopped && ++polls === 2) { stopping = text("#ovBtns"); again = button("#ovBtns", "stopBtn"); }
          return polls > 2 ? { ...job, status: "stopped", i: 4 } : { ...job, ...(stopped ? { stopping: "amy" } : {}) };
        },
        "api/jobs": { active: null, interrupted: [old] }, "api/run": () => new Promise(() => {}) });
      S.job = job; page("renderAll()");
      const running = button("#ovBtns", "stopBtn"), p = page("followJob")(job);
      document.querySelector("#stopBtn").onclick();
      await p; await settle();
      const end = { title: title(), sub: text("#ovSub"), btns: text("#ovBtns") };
      document.querySelector("#resumeBtn").onclick(); await settle();
      return { running: !!running, stopping, again, end, sent };""")
    assert r["running"] and "正在停" in r["stopping"] and r["again"] is None
    assert r["end"]["title"] == "停在第 4 / 10 張" and "讀完的 4 張都留著" in r["end"]["sub"]
    assert "接著讀" in r["end"]["btns"]
    assert r["sent"] == [["api/stop", {"set": "x"}], ["api/run", {"set": "x", "resume": "x-20261223-100000-aaaa-live"}]]


def test_the_progress_says_how_many_are_read_and_how_many_reused():
    r = ui("""
      box({ docs: [DOC] });
      const see = (more) => { S.job = { id: "J", set: "x", live: true, status: "reading", i: 1, n: 10, ...more }; page("renderOverview()"); return text("#periodCard"); };
      return [see({ n_to_read: 3, avg_s: 20 }), see({ n_to_read: 0 }), see({ n_to_read: 10 }), see({ status: "loading model", n: 0, model_elapsed_s: 7.4 })];""")
    some, none, all_, load = r
    assert "要讀 3 張，其他 7 張用上次讀到的內容" in some and "大約還要 1 分鐘" in some      # 3 to read, not 9
    assert "10 張都讀過了" in none
    assert "上次讀到的內容" not in all_
    assert "已經過 7 秒" in load


def test_the_stop_button_is_not_replaced_while_the_page_redraws():
    """The page draws the progress again every 0.6 seconds; a button replaced between press and release loses the click."""
    r = ui("""
      box({ docs: [DOC] });
      S.job = { id: "J", set: "x", live: true, status: "reading", i: 1, n: 10 }; page("renderOverview()");
      const el = document.querySelector("#ovBtns"); let writes = 0, v = el.innerHTML;
      Object.defineProperty(el, "innerHTML", { get: () => v, set: (x) => { writes++; v = x; } });
      S.job = { ...S.job, i: 2 }; page("renderOverview()"); page("renderOverview()");
      const same = writes; S.job = null; page("renderOverview()");
      return [same, writes, !!button("#ovBtns", "runBtn")];""")
    assert r == [0, 1, True]


@pytest.mark.parametrize("lang,want", [("zh", "硬碟滿了，請清出空間"), ("en", "The disk is full; free some space")])
def test_why_a_check_failed_is_in_the_servers_own_words(lang, want):
    r = ui(f"""
      S.lang = "{lang}";
      const err = {{ status: "error", error: "硬碟滿了，請清出空間", error_en: "The disk is full; free some space" }};
      box({{ docs: [DOC] }}, {{ jobEnd: err, interrupted: [] }});
      const first = text("#ovSub"), again = button("#ovBtns", "runBtn");
      box({{ docs: [DOC] }}, {{ jobEnd: null, interrupted: [{{ ...err, run_id: "r", i: 5, n: 9, n_done: 5 }}] }});     // the page was closed meanwhile
      return {{ first, again, later: text("#ovSub"), title: title(), resume: button("#ovBtns", "resumeBtn"), t: page("t")("errTitle") }};""")
    assert want in r["first"] and r["again"] and "disabled" not in r["again"]
    assert want in r["later"] and "5" in r["later"] and r["title"] == r["t"] and r["resume"]


# ---------- reading again ----------
def test_a_check_reads_only_what_is_new_unless_everything_is_asked_for_again():
    r = ui("""
      const go = async (checked, fresh) => {
        if (fresh) box({ docs: [DOC] }); else { start([[DOC.doc_id, [], {}]]); S.inbox.docs = [DOC]; S.inbox.unread = []; }
        S.interrupted = []; sent.length = 0;
        answer({ "api/inbox": S.inbox, "api/run": () => new Promise(() => {}) });
        const p = page("confirmRun()"); await settle();
        const body = text("#cfBody"), offered = html("#cfBody").includes('id="rereadAll"');
        document.querySelector("#rereadAll").checked = checked;
        document.querySelector("#confirm").close("ok"); await p; await settle(3);
        return { body, offered, sent: [...sent] };
      };
      return [await go(false, true), await go(false, false), await go(true, false)];""")
    first, new, everything = r
    assert "讀過的不會再讀一次" in first["body"] and first["offered"] is False
    assert new["offered"] and "全部重新讀" in new["body"]
    assert first["sent"] == new["sent"] == [["api/run", {"set": "x", "live": True}]]
    assert everything["sent"] == [["api/run", {"set": "x", "live": True, "reread": True}]]


def test_one_voucher_can_be_read_again_and_comes_back_when_it_is_done():
    r = ui("""
      const id = DOC.doc_id;
      start([[id, ["OVER_LIMIT"], {}]]); S.inbox.docs[0].image = DOC.image; S.inbox.unread = [];
      page("openDoc")(id, "todo"); load();
      const offered = !!button("#editHint", "rereadBtn");
      const run = { ...S.run }, job = { id: "J", set: "x", live: true, status: "queued", i: 0, n: 1, reread: id };
      let polls = 0;
      answer({ "api/run": job, "api/job/J": () => (++polls > 1 ? { ...job, status: "done", run_id: "x-20261223-110000-bbbb-live" } : job),
        "api/runs": ["x-20261223-110000-bbbb-live"], "api/result": run, "api/review": S.review, "api/inbox": S.inbox });
      document.querySelector("#rereadBtn").onclick();
      const during = S.screen; await settle(80);
      return { offered, during, sent, screen: S.screen, doc: S.view?.docId, run: S.runId };""")
    assert r["offered"] and r["during"] == "queue"
    assert r["sent"] == [["api/run", {"set": "x", "live": True, "reread": "C1/2026-09/a.jpg"}]]
    assert r["screen"] == "review" and r["doc"] == "C1/2026-09/a.jpg" and r["run"] == "x-20261223-110000-bbbb-live"


def test_what_only_the_real_program_can_do_stays_out_of_demo_and_booth():
    r = ui("""
      const id = DOC.doc_id;
      const see = (state) => {
        start([[id, ["OVER_LIMIT"], {}]]); S.inbox.unread = []; Object.assign(S, { demo: false, status: { model_state: { state: "loading", elapsed_s: 3 } } }); S.me.booth = false; S.me.open_folder = false;
        Object.assign(S, state); if (state.booth) S.me.booth = true;
        page("renderAll()"); const notes = text("#ovModel");
        page("openDoc")(id, "todo"); load(); const reread = html("#editHint").includes("rereadBtn");
        S.screen = "queue"; S.view = null; S.job = { id: "J", set: "x", live: true, status: "reading", i: 1, n: 2 }; page("renderOverview()");
        const stop = !!button("#ovBtns", "stopBtn"); S.job = null;
        return [notes !== "", reread, stop];
      };
      return [see({}), see({ demo: true }), see({ booth: true })];""")
    assert r == [[True, True, True], [False, False, False], [False, False, False]]


# ---------- the export ----------
def test_the_export_saves_excel_and_offers_csv_as_the_second_choice():
    r = ui("""
      const saved = []; ctx.atob = atob;
      ctx.URL = { createObjectURL: (b) => { saved.push([b.type, b.size]); return "blob:x"; }, revokeObjectURL() {} };
      const go = async (csv) => {
        start([["a", [], {}]]); S.review.status = { a: "READY" }; saved.length = 0;
        const urls = [];
        answer({ "api/export": (u) => { urls.push(u); return { csv: { name: "m.csv", csv: "client_id,status\\nC1,READY\\n" }, xlsx: { name: "m.xlsx", b64: "UEsDBA==" } }; },
          "api/review": { ...S.review, exports: [{ user: "amy", ts: "2026-12-23T00:00:00Z" }] } });
        const p = page("confirmExport()"), ok = document.querySelector("#cfOk").textContent, body = text("#cfBody");
        if (csv) document.querySelector("#expCsv").onclick(); else document.querySelector("#confirm").close("ok");
        await p;
        return { ok, body, urls, saved: [...saved], files: text("#resFiles"), screen: S.screen, rows: S.result.rows.length };
      };
      return [await go(false), await go(true)];""")
    excel, csv_ = r
    assert "Excel" in excel["ok"] and "CSV" in excel["body"] and "開頭的 0" in excel["body"]
    assert excel["urls"] == ["api/export?run=x-20261101-000000-live&format=both&lang=zh"]   # one request, one entry on record
    assert excel["saved"][0][0].endswith("sheet") and excel["saved"][0][1] == 4
    assert csv_["saved"][0][0].startswith("text/csv")
    for x in r:
        assert x["screen"] == "result" and x["rows"] == 2 and len(x["saved"]) == 1
        assert "m.xlsx" in x["files"] and "m.csv" in x["files"] and "401_summary" in x["files"]


def test_the_demo_can_be_walked_to_the_export_with_vouchers_that_need_the_paper():
    r = ui("""
      const paper = [{ rule_id: "READ_REVIEW", evidence_fields: ["date"] }];
      start([["a", ["DUP_CROSS_MONTH"], {}], ["b", paper, {}], ["c", paper, {}]]);
      const real = !!button("#demoBar", "demoDefer");
      page("startDemo()"); const first = !!button("#demoBar", "demoDefer");
      page("demoFill()"); const bar = text("#demoBar");
      document.querySelector("#demoDefer").onclick();
      const out = { real, first, bar, decided: decided(), left: text("#demoBar"), exp: button("#ovBtns", "exportBtn") };
      page("undoLast()");
      return { ...out, undone: decided() };""")
    assert r["real"] is False and r["first"] is False           # the suggestions first; never outside demo mode
    assert "剩下 2 張要看紙本" in r["bar"] and "這 2 張先留到下期" in r["bar"]
    assert r["decided"] == {"a": "exclude", "b": "defer", "c": "defer"} and "要看紙本" not in r["left"]
    assert "primary" in r["exp"] and r["undone"] == {"a": "exclude"}
