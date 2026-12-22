"""Running a check from the web app: what is read again, Stop and continue, the model's state, a full or locked disk,
a second start. The reader is a stand-in; the server, the pipeline, the rules and the logs are the real ones."""
import json
import os
import stat
import sys
import threading
import time

import pytest

from ledger_room import get_model, pipeline
from ledger_room import reader as reader_mod
from ledger_room.pipeline import AuditLog
from tests.test_web_review import _get, web  # noqa: F401  (fixture)
from tests.test_web_security import KEY, post
from web import server

A, B, C = (f"C01/2026-09/{n}.jpg" for n in "abc")


class Reader:
    """Counts what it reads; `gate` (an Event) holds each reading until it is set."""
    device = "FAKE"
    seen: list[str] = []
    gate = None
    load = staticmethod(lambda: None)

    def __init__(self, model_dir):
        type(self).load()
        self.model_id = os.path.basename(model_dir)

    def read_raw(self, path):
        type(self).seen.append(path.name)
        if self.gate:
            self.gate.wait(10)
        return {"timing": {"total_s": 0.01}}

    def read(self, path, raw):
        return {"fields": {"doc_type": "receipt", "total": 100, "items": []}, "provenance": {}, "boxes": {},
                "timing": raw["timing"], "image_size": [8, 8], "ocr_lines": []}


@pytest.fixture
def app(web, tmp_path, monkeypatch):  # noqa: F811
    port, out, _ = web
    model = tmp_path / "models" / "fake-model"
    model.mkdir(parents=True)
    for ext in ("xml", "bin"):
        (model / f"openvino_language_model.{ext}").write_text("x")
    monkeypatch.setenv("LEDGER_MODEL_DIR", str(model))
    monkeypatch.setenv("LEDGER_AGENT", "0")
    monkeypatch.setattr(reader_mod, "Reader", Reader)
    monkeypatch.setattr(reader_mod, "DEFAULT_MODEL_DIR", str(model))
    monkeypatch.setattr(Reader, "seen", [])
    monkeypatch.setattr(Reader, "gate", None)
    monkeypatch.setattr(Reader, "load", staticmethod(lambda: None))
    monkeypatch.setattr(server, "_reader", None)
    monkeypatch.setattr(server, "warm_up", lambda r: None, raising=False)
    monkeypatch.setattr(server, "MODEL", {"since": None, "took_s": None, "error": None}, raising=False)
    for n in "ab":
        (server.DATA / "heldout" / "clients" / "C01" / "2026-09" / f"{n}.jpg").write_bytes(b"image " + n.encode())
    return port, out


def add_c():
    (server.DATA / "heldout" / "clients" / "C01" / "2026-09" / "c.jpg").write_bytes(b"image c")


def start(port, **body):
    code, b, _ = post(port, "/api/run", {"set": "heldout", **(body or {"live": True})})
    j = json.loads(b)
    assert code == 200, j
    return j["id"]


def wait(port, jid, *states):
    for _ in range(400):
        j = _get(port, f"/api/job/{jid}")[1]
        if j["status"] in (states or ("done", "error", "stopped")):
            return j
        time.sleep(0.02)
    raise AssertionError(j)


def check(port, **body):
    Reader.seen.clear()
    j = wait(port, start(port, **body))
    return j, list(Reader.seen)


def until(f):
    for _ in range(400):
        if f():
            return
        time.sleep(0.02)
    raise AssertionError("timed out")


# ---------------------------------------------------------------- what is read again

def test_a_new_voucher_is_the_only_one_read(app):
    port, _ = app
    assert check(port)[1] == ["a.jpg", "b.jpg"]
    add_c()
    j, read = check(port)
    assert j["status"] == "done" and read == ["c.jpg"]
    assert j["n"] == 3 and j["n_to_read"] == 1


def test_reading_all_again_and_reading_one_again(app):
    port, _ = app
    check(port)
    assert check(port, reread=True)[1] == ["a.jpg", "b.jpg"]
    j, read = check(port, reread=B)
    assert j["status"] == "done" and read == ["b.jpg"] and j["summary"]["n_docs"] == 2
    assert post(port, "/api/run", {"set": "heldout", "reread": "C01/2026-09/zzz.jpg"})[0] == 400


def test_a_reading_damaged_by_a_power_cut_is_read_again(app):
    port, out = app
    check(port)
    for p in (out / "cache").glob("*.json"):
        p.write_bytes(b"\0" * 40)
    j, read = check(port)
    assert j["status"] == "done" and read == ["a.jpg", "b.jpg"]


# ---------------------------------------------------------------- stop and continue

def test_stop_ends_after_the_voucher_being_read_and_continues_with_the_rest(app, monkeypatch):
    port, _ = app
    add_c()
    gate = threading.Event()
    monkeypatch.setattr(Reader, "gate", gate)
    jid = start(port)
    until(lambda: Reader.seen == ["a.jpg"])
    code, b, _ = post(port, "/api/stop", {"set": "heldout"})
    assert code == 200 and json.loads(b)["stopping"]
    gate.set()
    j = wait(port, jid)
    assert j["status"] == "stopped" and j["i"] == 1 and Reader.seen == ["a.jpg"]
    assert post(port, "/api/stop", {"set": "heldout"})[0] == 409
    left = _get(port, "/api/jobs?set=heldout")[1]
    assert left["active"] is None
    assert left["interrupted"][0]["status"] == "stopped" and left["interrupted"][0]["n_done"] == 1
    j, read = check(port, resume=j["run_id"])
    assert j["status"] == "done" and read == ["b.jpg", "c.jpg"]
    assert _get(port, "/api/jobs?set=heldout")[1]["interrupted"] == []


def test_continuing_a_stopped_read_all_again_still_reads_the_rest_again(app, monkeypatch):
    port, _ = app
    check(port)
    Reader.seen.clear()
    gate = threading.Event()
    monkeypatch.setattr(Reader, "gate", gate)
    jid = start(port, reread=True)
    until(lambda: Reader.seen == ["a.jpg"])
    post(port, "/api/stop", {"set": "heldout"})
    gate.set()
    j, read = check(port, resume=wait(port, jid)["run_id"])
    assert j["status"] == "done" and read == ["b.jpg"]


def test_stop_works_while_the_model_loads(app, monkeypatch):
    port, _ = app
    loaded = threading.Event()
    monkeypatch.setattr(Reader, "load", staticmethod(lambda: loaded.wait(10)))
    jid = start(port)
    j = wait(port, jid, "loading model")
    assert j["n"] == 2
    post(port, "/api/stop", {"set": "heldout"})
    assert wait(port, jid)["status"] == "stopped" and not loaded.is_set()
    loaded.set()
    until(lambda: server._reader is not None)       # the load was not wasted
    assert Reader.seen == []


def test_a_finished_check_ends_the_offer_to_continue_an_older_one(app):
    port, out = app
    rid = "heldout-20261109-110000-bbbb-live"
    (out / "runs" / rid).mkdir()
    (out / "runs" / rid / "job.json").write_text(json.dumps(
        {"set": "heldout", "status": "error", "i": 1, "n": 2, "run_id": rid, "done": [A], "error": "x"}), encoding="utf-8")
    assert _get(port, "/api/jobs?set=heldout")[1]["interrupted"][0]["error"] == "x"
    check(port)
    assert _get(port, "/api/jobs?set=heldout")[1]["interrupted"] == []


# ---------------------------------------------------------------- the model

def test_without_the_model_what_was_read_still_works_and_the_rest_says_what_to_run(app, monkeypatch, tmp_path):
    port, _ = app
    check(port)
    monkeypatch.setattr(server, "_reader", None)
    for f in (tmp_path / "models" / "fake-model").iterdir():
        f.unlink()
    st = _get(port, "/api/status")[1]["model_state"]
    assert st["state"] == "no_model" and "-m ledger_room.get_model" in st["error"] and "-m ledger_room.get_model" in st["error_en"]
    assert check(port)[0]["status"] == "done"
    add_c()
    j, read = check(port)
    assert j["status"] == "error" and j["error_code"] == "no_model" and "-m ledger_room.get_model" in j["error"] and not read


def test_a_check_with_nothing_to_read_does_not_wait_for_the_model(app, monkeypatch):
    port, _ = app
    check(port)
    monkeypatch.setattr(server, "_reader", None)
    loaded = threading.Event()
    monkeypatch.setattr(Reader, "load", staticmethod(lambda: loaded.wait(10)))
    t = threading.Thread(target=server.get_reader, daemon=True)
    t.start()
    until(lambda: _get(port, "/api/status")[1]["model_state"]["state"] == "loading")
    assert check(port)[0]["status"] == "done"
    assert _get(port, "/api/status")[1]["model_state"]["elapsed_s"] >= 0
    loaded.set()
    t.join(10)
    assert _get(port, "/api/status")[1]["model_state"]["state"] == "ready"


def test_a_failed_load_says_why_in_chinese_and_can_be_tried_again(app, monkeypatch):
    port, _ = app

    def fail():
        raise RuntimeError("Exception from src/plugins/intel_gpu: CL_OUT_OF_HOST_MEMORY")
    monkeypatch.setattr(Reader, "load", staticmethod(fail))
    j, _ = check(port)
    st = _get(port, "/api/status")[1]["model_state"]
    assert j["status"] == "error" and j["error"].startswith("記憶體不夠") and "CL_OUT" not in j["error"]
    assert st["state"] == "failed" and st["error"] == j["error"]
    monkeypatch.setattr(Reader, "load", staticmethod(lambda: None))
    assert check(port)[0]["status"] == "done"


def test_the_model_is_looked_for_in_three_places(monkeypatch, tmp_path):
    monkeypatch.delenv("LEDGER_MODEL_DIR", raising=False)
    monkeypatch.setattr(get_model, "PROJECT_DIR", tmp_path / "models" / get_model.NAME)
    assert get_model.find_model_dir() == rf"E:\models\{get_model.NAME}"
    get_model.PROJECT_DIR.mkdir(parents=True)
    for ext in ("xml", "bin"):
        (get_model.PROJECT_DIR / f"openvino_language_model.{ext}").write_text("x")
    assert get_model.find_model_dir() == str(get_model.PROJECT_DIR)
    monkeypatch.setenv("LEDGER_MODEL_DIR", "D:/mine")
    assert get_model.find_model_dir() == "D:/mine"


# ---------------------------------------------------------------- a disk that cannot be written

def test_a_reading_that_cannot_be_saved_stops_the_check_and_says_it_is_the_disk(app):
    port, out = app
    p = server.DATA / "heldout" / "clients" / "C01" / "2026-09" / "b.jpg"
    blocked = out / "cache" / f"{pipeline.cache_key(pipeline.sha256_file(p), 'fake-model', raw=True)}.json"
    blocked.mkdir(parents=True)          # a folder where the file should go: the write fails on every OS
    add_c()
    j, read = check(port)
    assert j["status"] == "error" and j["error_code"] == "disk" and "硬碟" in j["error"]
    assert read == ["a.jpg", "b.jpg"] and not j.get("n_failed")
    blocked.rmdir()
    j, read = check(port, resume=j["run_id"])
    assert j["status"] == "done" and read == ["b.jpg", "c.jpg"]


def test_a_decision_that_cannot_be_saved_says_so_and_the_log_stays_whole(web):  # noqa: F811
    port, out, run = web
    b, log = "C01/2026-09/b.jpg", out / "runs" / run / "review.jsonl"
    assert post(port, "/api/review", {"run": run, "doc_id": b, "decision": "confirm"})[0] == 200
    os.chmod(log, stat.S_IREAD)
    try:
        code, body, _ = post(port, "/api/review", {"run": run, "doc_id": b, "decision": "exclude"})
    finally:
        os.chmod(log, stat.S_IREAD | stat.S_IWRITE)
    assert code == 503 and json.loads(body)["code"] == "disk" and "存不進硬碟" in json.loads(body)["error"]
    assert post(port, "/api/review", {"run": run, "doc_id": b, "decision": "exclude"})[0] == 200
    r = _get(port, f"/api/review?run={run}")[1]
    assert r["log_ok"] is True and r["decisions"][b]["decision"] == "exclude"


def test_a_half_written_entry_is_taken_back(tmp_path, monkeypatch):
    p = tmp_path / "log.jsonl"
    log = AuditLog(p, key=KEY)
    log.add("one")
    opened = type(p).open

    def half(self, *a, **k):
        f = opened(self, *a, **k)
        if a and a[0] == "a":
            write = f.write

            def w(s):
                write(s[:20])
                f.flush()
                raise OSError(28, "No space left on device")
            f.write = w
        return f
    monkeypatch.setattr(type(p), "open", half)
    with pytest.raises(OSError):
        log.add("two")
    monkeypatch.setattr(type(p), "open", opened)
    log.add("three")
    assert AuditLog.verify_detail(p, KEY, head=True) == {"chain_ok": True, "mac_ok": True, "n": 2, "tail_ok": True}


# ---------------------------------------------------------------- sleep

def test_the_computer_is_kept_awake_during_a_check_only(app, monkeypatch):
    port, _ = app
    calls = []
    monkeypatch.setattr(server, "keep_awake", lambda on: calls.append((on, list(Reader.seen))))
    check(port)
    until(lambda: len(calls) == 2)
    assert calls == [(True, []), (False, ["a.jpg", "b.jpg"])]
    monkeypatch.setattr(server.pipeline, "audit", lambda *a, **k: 1 / 0)
    calls.clear()
    assert check(port)[0]["status"] == "error"
    until(lambda: [on for on, _ in calls] == [True, False])


@pytest.mark.skipif(os.name != "nt", reason="Windows power request")
def test_keep_awake_sets_and_clears_the_windows_power_request():
    import ctypes
    k = ctypes.windll.kernel32.SetThreadExecutionState
    k.restype = ctypes.c_uint
    server.keep_awake(True)
    assert k(ctypes.c_uint(0x80000001)) == 0x80000001       # the call returns the state before it
    server.keep_awake(False)
    assert k(ctypes.c_uint(0x80000000)) == 0x80000000


# ---------------------------------------------------------------- starting it twice

@pytest.fixture
def launch(web, monkeypatch):  # noqa: F811
    """main() in a thread, as `python -m web.server --port N --no-preload` would run it."""
    _, out, _ = web
    servers, opened = [], []

    class Srv(server.Server):
        def __init__(self, *a):
            super().__init__(*a)
            servers.append(self)
    monkeypatch.setattr(server, "Server", Srv)
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url))
    monkeypatch.setattr(pipeline, "STRICT", pipeline.STRICT)
    monkeypatch.setattr(server.privacy, "encryption_self_check", lambda p, **k: {"status": "encrypted"})
    for k in ("host", "port", "users", "local", "tls", "secure"):
        monkeypatch.setitem(server.CFG, k, server.CFG[k])
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    threads = []

    def go(*extra):
        monkeypatch.setattr(sys, "argv", ["web.server", "--port", str(port), *extra])
        err = []

        def run():
            try:
                server.main()
            except SystemExit as e:
                err.append(str(e.code))
        t = threading.Thread(target=run, daemon=True)
        t.start()
        threads.append(t)
        return t, err
    yield go, port, out / "oplog.jsonl", opened
    for s in servers:
        s.shutdown()
        s.server_close()
    for t in threads:
        t.join(10)


def _up(port):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request("GET", "/api/me")
        return c.getresponse().status == 200
    except OSError:
        return False
    finally:
        c.close()


def test_a_second_start_opens_the_page_and_leaves_the_log_alone(launch, capsys):
    go, port, oplog, opened = launch
    go("--no-preload")
    until(lambda: _up(port))
    until(lambda: "encryption_check" in oplog.read_text(encoding="utf-8"))
    before = oplog.read_bytes()
    t, err = go("--no-preload")
    t.join(10)
    assert not t.is_alive() and not err
    assert opened == [f"http://127.0.0.1:{port}"] and "已經開著了" in capsys.readouterr().out
    assert oplog.read_bytes() == before
    v = _get(port, "/api/oplog")[1]
    assert v["verified"] is True and [e["event"] for e in v["entries"]].count("server_start") == 1


def test_a_port_taken_by_another_program_is_said_so(launch):
    import socket
    go, port, oplog, opened = launch
    before = oplog.read_bytes() if oplog.exists() else b""
    with socket.socket() as s:
        s.bind(("127.0.0.1", port))
        s.listen()
        s.settimeout(0.1)
        t, err = go("--no-preload")
        t.join(15)
    assert not t.is_alive() and err and "被別的程式佔用" in err[0] and not opened
    assert (oplog.read_bytes() if oplog.exists() else b"") == before
