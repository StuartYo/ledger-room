"""An inbox someone sets up by hand: a mistake in it is said in plain words and only affects that inbox, a new folder
shows up without being registered, real data is never marked as sample data, 啟動.bat says what is missing."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ledger_room import pipeline
from tests.test_web_review import CLIENT, _get, _result, web  # noqa: F401  (fixture)
from tests.test_web_security import post
from web import server

ROOT = Path(__file__).resolve().parents[1]
GOOD = {"clients": [{"id": "A01", "name": "甲", "ubn": "12345675", "period": ["2026-11-01", "2026-12-31"]}]}


def make(name, raw=None, folder="A01", **client):
    """data/<name> with one client folder holding one picture."""
    d = server.DATA / name
    (d / "clients" / folder / "2026-11").mkdir(parents=True)
    (d / "clients" / folder / "2026-11" / "x.jpg").write_bytes(b"jpg")
    if raw is None:
        raw = json.dumps({"clients": [{k: v for k, v in (GOOD["clients"][0] | client).items() if v is not None}]},
                         ensure_ascii=False).encode("utf-8")
    (d / "clients.json").write_bytes(raw)


TEXT = json.dumps(GOOD, ensure_ascii=False, indent=2)
BROKEN = {
    "trailing comma": (dict(raw=TEXT.replace("]\n    }", "],\n    }").encode()), ["第 10 行", "逗號", "刪掉"]),
    "missing comma": (dict(raw=TEXT.replace('"A01",', '"A01"').encode()), ["第 5 行", "逗號"]),
    "saved as Big5": (dict(raw=TEXT.encode("cp950")), ["UTF-8", "另存新檔"]),
    "no client list": (dict(raw=b"{}"), ["clients", "範本"]),
    "no period": (dict(period=None), ["A01", "沒有寫 period", "2026-11-01"]),
    "period in ROC years": (dict(period=["115-11-01", "115-12-31"]), ["A01", "period", "2026-11-01"]),
    "ubn without quotes": (dict(ubn=12345675), ["A01", "統一編號", "8 個數字"]),
    "limit in quotes": (dict(policy={"meal": "2,000"}), ["A01", "meal", "數字"]),
    "folder not in the list": (dict(folder="王老闆"), ["clients/王老闆", "A01", "改名"]),
}


@pytest.mark.parametrize("case", BROKEN)
def test_a_broken_inbox_says_where_and_how_to_fix_it_and_the_others_work(web, monkeypatch, case):  # noqa: F811
    port, _, _ = web
    how, words = BROKEN[case]
    make("mine", **how)
    monkeypatch.setattr(server, "run_job", lambda *a: pytest.fail("the check started"))
    code, boxes = _get(port, "/api/inboxes")
    assert code == 200
    by = {b["set"]: b for b in boxes}
    assert by["heldout"]["problems"] == [] and by["heldout"]["n_docs"] == 2 and by["mine"]["synthetic"] is False
    assert _get(port, "/api/inbox?set=heldout")[0] == 200
    code, box = _get(port, "/api/inbox?set=mine")
    zh = box["problems"][0]["zh"]
    assert code == 200 and len(box["problems"]) == 1 and zh.startswith("data/mine/clients") and all(w in zh for w in words), zh
    assert box["problems"][0]["en"].isascii() or case in ("trailing comma", "missing comma", "no client list", "folder not in the list")
    code, r, _ = post(port, "/api/run", {"set": "mine", "live": True})
    assert code == 400 and json.loads(r)["error"] == zh


def test_a_byte_order_mark_is_fine(web):  # noqa: F811
    port, _, _ = web
    make("mine", raw=b"\xef\xbb\xbf" + TEXT.encode())
    box = _get(port, "/api/inbox?set=mine")[1]
    assert box["problems"] == [] and len(box["docs"]) == 1


def test_a_new_folder_shows_up_by_itself_but_not_private_or_evaluation_ones(web):  # noqa: F811
    port, _, _ = web
    make("mine", raw=json.dumps(GOOD | {"name": "我的公司"}, ensure_ascii=False).encode())
    make("private_y")
    make("hard")
    boxes = _get(port, "/api/inboxes")[1]
    assert [b["set"] for b in boxes] == ["heldout", "mine"]
    assert boxes[1]["name"]["zh"] == "我的公司" and boxes[0]["name"]["zh"].startswith("範例事務所 A")


def test_a_chinese_folder_name_is_asked_to_be_renamed(web):  # noqa: F811
    port, _, _ = web
    make("王記")
    p = [b for b in _get(port, "/api/inboxes")[1] if b["set"] == "王記"][0]["problems"]
    assert len(p) == 1 and "my_company" in p[0]["zh"]


def test_every_inbox_in_the_repository_can_be_checked():
    for p in sorted((ROOT / "data").glob("*/clients.json")):
        if not p.parent.name.startswith("private_"):
            assert pipeline.inbox_problems(p.parent.name) == [], p.parent.name


def test_the_template_only_needs_the_company_filled_in(web):  # noqa: F811
    port, _, _ = web
    shutil.copytree(ROOT / "data" / "範本" / "my_company", server.DATA / "my_company")
    box = _get(port, "/api/inbox?set=my_company")[1]
    assert len(box["problems"]) == 1 and "統一編號" in box["problems"][0]["zh"] and box["synthetic"] is False
    p = server.DATA / "my_company" / "clients.json"
    p.write_text(p.read_text(encoding="utf-8").replace("填 8 碼統一編號", "12345675"), encoding="utf-8")
    assert _get(port, "/api/inbox?set=my_company")[1]["problems"] == []


# ---------------------------------------------------------------- sample data or real data

@pytest.mark.parametrize("synthetic", [True, False])
def test_the_result_says_whether_the_inbox_is_sample_data(web, monkeypatch, synthetic):  # noqa: F811
    make("mine", raw=json.dumps(GOOD | {"synthetic": synthetic}).encode())
    monkeypatch.setattr(pipeline, "read_docs", lambda docs, *a, **k: {
        d["doc_id"]: {"fields": {}, "provenance": {}, "boxes": {}, "timing": {}, "sha256": "0"} for d in docs})
    assert pipeline.audit("mine")["synthetic"] is synthetic


def test_demo_mode_is_refused_for_an_old_real_result_even_when_its_inbox_is_gone(web):  # noqa: F811
    port, out, _ = web
    run = out / "runs" / "acme-20261108-100000-aaaa-live"
    run.mkdir()
    (run / "result.json").write_text(json.dumps(_result() | {"synthetic": True, "summary": {"set": "acme"}}), encoding="utf-8")
    code, body, _ = post(port, "/api/demo-export", {"run": run.name, "decisions": {}})
    assert code == 403 and json.loads(body)["code"] == "not_synthetic"


# ---------------------------------------------------------------- files on disk

@pytest.mark.parametrize("name", ["安裝.bat", "啟動.bat", "展示.bat"])
def test_the_start_file_is_one_cmd_can_read(name):
    b = (ROOT / name).read_bytes()
    assert b"LEDGER_START_UTF8 goto utf8" in b
    assert b.count(b"\n") == b.count(b"\r\n") and not b.startswith(b"\xef\xbb\xbf")
    assert b[:b.index(b"chcp 65001")].isascii()


@pytest.mark.skipif(os.name != "nt", reason="cmd.exe")
@pytest.mark.parametrize("failing", [0, 1])
def test_what_the_start_file_says_is_shown_whole(tmp_path, failing):
    """Every line of the message, in a window of its own as after a double click: that one starts in the code page of the
    system (950), where cmd cuts UTF-8 lines in the middle and runs the rest as a command. 0: not installed, 1: the app failed."""
    d = tmp_path / "記帳 資料夾 (1) & 備份"
    d.mkdir()
    lines = (ROOT / "啟動.bat").read_bytes().decode("utf-8").replace("pause >nul", "rem").split("\r\n")
    python = [i for i, x in enumerate(lines) if x.startswith('".venv')]
    assert len(python) == 2
    for n, i in enumerate(python):
        lines[i] = f"cmd /c exit {int(n == failing)}"
    block = lines[python[failing]:]
    want = [x.strip()[5:].strip() for x in block[:block.index(")")] if x.strip().startswith("echo ")]
    bat = d / "啟動.bat"
    bat.write_bytes("\r\n".join(lines).encode("utf-8"))
    r = subprocess.run(f'cmd /c ""{bat}" --port 1"', stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    assert r.stderr.decode("utf-8", "replace") == ""
    assert [x.strip() for x in r.stdout.decode("utf-8").splitlines() if x.strip()] == want
    assert r.returncode == 1 and len(want) >= 3


@pytest.mark.skipif(os.name != "nt", reason="cmd.exe")
@pytest.mark.parametrize("name", ["啟動.bat", "展示.bat"])
def test_the_start_file_says_what_to_install(tmp_path, name):
    d = tmp_path / "記帳 資料夾 (1)"
    d.mkdir()
    for f in {"啟動.bat", name}:
        shutil.copy(ROOT / f, d)
    r = subprocess.run(["cmd", "/c", str(d / name)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    out = r.stdout.decode("utf-8")
    assert r.returncode == 1 and r.stderr == b""
    assert "還沒有裝好" in out and "先按兩下 安裝.bat" in out


@pytest.mark.skipif(os.name != "nt", reason="cmd.exe")
@pytest.mark.parametrize("codes,says", [((1,), "還沒有 Python 3.12"), ((0, 1), "沒有裝完"), ((0, 0, 1), "沒有裝完"),
                                        ((0, 0, 0, 1), "沒有裝完"), ((0, 0, 0, 0), "裝好了。之後都不用連網路")])
def test_the_installer_says_how_it_went(tmp_path, codes, says):
    """The four commands (Python there?, environment, parts, model) replaced by their exit codes."""
    d = tmp_path / "記帳 資料夾 (1)"
    d.mkdir()
    lines = (ROOT / "安裝.bat").read_bytes().decode("utf-8").replace("pause >nul", "rem").split("\r\n")
    runs = [i for i, x in enumerate(lines) if x.startswith(("py -3.12", '".venv', "if not exist"))]
    assert len(runs) == 4
    for i, code in zip(runs, codes):
        lines[i] = f"cmd /c exit {code}"
    (d / "安裝.bat").write_bytes("\r\n".join(lines).encode("utf-8"))
    r = subprocess.run(["cmd", "/c", str(d / "安裝.bat")], stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    out = r.stdout.decode("utf-8")
    assert says in out and r.stderr == b"" and r.returncode == int(any(codes))
    assert ("裝好了。" in out) == (not any(codes))


def test_a_folder_someone_adds_is_not_put_in_git():
    r = subprocess.run(["git", "check-ignore", "data/my_company/clients/A01/2026-11/1.jpg", "data/demo/clients.json"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 128:
        pytest.skip("not a git checkout")
    assert r.stdout.split() == ["data/my_company/clients/A01/2026-11/1.jpg"]


def test_a_check_belongs_to_the_inbox_with_that_whole_name():
    assert server.is_run_of("acme-20261223-120000-ab12-live", "acme")
    assert not server.is_run_of("acme-2-20261223-120000-ab12-live", "acme")
