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
      const file = () => { page("openDoc")(id, "todo"); const f = document.querySelector("#viewFile").textContent; page("go")("documents"); return [f, text("#docGrid")]; };
      const zh = file(); S.lang = "en";
      return [zh, file()];""")
    (zh, zgrid), (en, egrid) = r
    assert "scan.pdf" in zh and "第 2 頁，共 3 頁" in zh and "第2頁" not in zh and "第 2 頁，共 3 頁" in zgrid
    assert "scan.pdf" in en and "page 2 of 3" in en and "第2頁" not in en and "page 2 of 3" in egrid
