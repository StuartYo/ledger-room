"""The show table (python -m web.server --booth), the guessing game's answers, and the finished checks that ship with
the program (data/samples).

The game's answers are checked against two sources: the answer key written for the synthetic set, and what the rules
say today about the shipped reads. A rule change that makes a question wrong stops here."""
import getpass
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import pytest

from ledger_room import corrections, rules
from web import server
from tests.test_web_review import _get, web  # noqa: F401  (web is a fixture)
from tests.test_web_security import post, req

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "samples" / "runs"
QUIZ = json.loads(re.search(r"^const QUIZ = (\[.*?^\]);", (ROOT / "web/static/guess.js").read_text(encoding="utf-8"),
                            re.S | re.M)[1])
KEYED = {d["doc_id"]: d for d in json.loads((ROOT / "eval/expected_demo.json").read_text(encoding="utf-8"))["docs"]}
POSTS = sorted(set(re.findall(r'path == "(/api/[a-z-]+)"', (ROOT / "web/server.py").read_text(encoding="utf-8")
                              .split("def do_POST")[1])) - {"/api/demo-export"})


def _shipped(set_name):
    found = list(RUNS.glob(f"{set_name}-*/result.json"))
    assert len(found) == 1, f"data/samples should hold one check of {set_name}: python -m scripts.make_samples {set_name}"
    return json.loads(found[0].read_text(encoding="utf-8"))


def _shipped_run(set_name):
    return next(RUNS.glob(f"{set_name}-*")).name


def _snapshot(folder):
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns) for p in Path(folder).rglob("*") if p.is_file()}


# ---------- the questions ----------
@pytest.mark.parametrize("q", QUIZ, ids=lambda q: q["key"])
def test_quiz_answer_is_the_key_and_what_the_program_finds(q):
    stored = _shipped("demo")
    today = [asdict(e) for e in rules.run_rules(corrections._rule_docs(stored, None), {c["id"]: c for c in stored["clients"]})]

    def by_doc(exceptions):
        """READ_REVIEW on the answer is allowed for another field: it says a value was read from one source only (the
        wine invoice's number), not that something is wrong with the invoice. The other invoices must have nothing."""
        return {d: {e["rule_id"] for e in exceptions if e["doc_id"] == d and not
                    (d == q["answer"] and e["rule_id"] == "READ_REVIEW" and q["field"] not in e["evidence_fields"])}
                for d in q["view"]}
    found, found_today = by_doc(stored["exceptions"]), by_doc(today)
    assert q["answer"] in q["view"]
    for d in q["view"]:
        want = {q["rule"]} if d == q["answer"] else set()
        assert set(KEYED[d]["issues"]) | set(KEYED[d]["expect_routing"]) == want, f"{d}: the answer key disagrees"
        assert found[d] == want, f"{d}: the shipped check says {found[d]}. Pick another invoice in web/static/guess.js"
        assert found_today[d] == want, (f"{d}: the rules now say {found_today[d]}. Run python -m scripts.make_samples "
                                        "demo, then fix or replace this question in web/static/guess.js")


def test_quiz_words_match_the_invoices():
    read = {d["doc_id"]: d["fields"] for d in _shipped("demo")["docs"]}
    wine, late, ubn = QUIZ
    assert read[late["answer"]]["date"] == "2026-11-04"
    assert any(w in read[wine["answer"]]["items"][0]["desc"] for w in ("紅酒", "红酒"))      # the 2B model writes 红
    right = next(d for d in ubn["view"] if d != ubn["answer"])
    assert (read[ubn["answer"]]["seller_ubn"], read[right]["seller_ubn"]) == ("41110459", "41120459")


# ---------- the shipped checks ----------
def test_shipped_checks_are_synthetic_complete_and_name_no_computer():
    assert {p.name.split("-")[0] for p in RUNS.iterdir()} == {"demo", "heldout"}
    names = {getpass.getuser().lower(), socket.gethostname().lower(), Path.home().name.lower()}
    for run in RUNS.iterdir():
        res = json.loads((run / "result.json").read_text(encoding="utf-8"))
        assert res["synthetic"] is True
        assert {p.name for p in run.iterdir()} == {"result.json", "field_boxes.json", "crops"}
        for d in res["docs"]:
            assert (ROOT / "data" / d["image"]).is_file() and not d.get("read_failed")
        for text in ((run / "result.json").read_text(encoding="utf-8"), (run / "field_boxes.json").read_text(encoding="utf-8")):
            assert not re.search(r"\b[A-Za-z]:[\\/]|/home/|/Users/|\\\\", text)
            assert not [n for n in names if len(n) > 3 and n in text.lower()]
    assert sum(p.stat().st_size for p in RUNS.rglob("*") if p.is_file()) < 12_000_000


def test_a_fresh_download_gets_the_shipped_checks_and_own_results_stay(web, monkeypatch):
    port, out, run = web
    before = (out / "runs" / run / "result.json").read_bytes()
    monkeypatch.setattr(server, "SAMPLES", ROOT / "data" / "samples")
    copied = server.seed_samples()
    assert [r.split("-")[0] for r in copied] == ["demo"]            # heldout has a check of its own
    assert (out / "runs" / run / "result.json").read_bytes() == before
    assert server.seed_samples() == []
    shutil.rmtree(out / "runs")
    assert [r.split("-")[0] for r in server.seed_samples()] == ["demo", "heldout"]
    code, res = _get(port, f"/api/result?run={copied[0]}")
    assert code == 200 and len(res["docs"]) == 50
    assert _get(port, f"/api/audit-log?run={copied[0]}")[0] == 200


# ---------- the show table ----------
@pytest.mark.parametrize("path", POSTS + ["/api/anything-new"])
def test_booth_refuses_every_request_that_writes(web, monkeypatch, path):
    port, out, run = web
    monkeypatch.setitem(server.CFG, "booth", True)
    before = _snapshot(out)
    body = {"run": run, "doc_id": "C01/2026-09/b.jpg", "decision": "confirm", "set": "heldout", "live": True, "reason": "a reason",
            "field": "date", "value": "2026-09-11", "user": "a", "password": "b"}
    code, answer, _ = post(port, path, body)
    assert (code, json.loads(answer)["code"]) == (403, "booth")
    assert _snapshot(out) == before and server.JOBS == {} and server.UNMASK == {}


def test_booth_refuses_the_downloads_that_write_a_log(web, monkeypatch):
    port, out, run = web
    monkeypatch.setitem(server.CFG, "booth", True)
    before = _snapshot(out)
    for p in ("/api/export", "/api/export-summary"):
        assert _get(port, f"{p}?run={run}")[0] == 403
    assert _snapshot(out) == before


def test_post_routes_were_found():
    assert {"/api/run", "/api/review", "/api/correct", "/api/agent-override", "/api/unmask", "/api/login"} <= set(POSTS)


@pytest.fixture(scope="module")
def booth(tmp_path_factory):
    """The real command, on the real files, with no model and no user account."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "LEDGER_SECRETS_DIR": str(tmp_path_factory.mktemp("secrets")), "LEDGER_MODEL_DIR": "none"}
    p = subprocess.Popen([sys.executable, "-m", "web.server", "--booth", "--all-inboxes", "--port", str(port)], cwd=ROOT, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            try:
                req(port, "GET", "/api/me")
                break
            except OSError:
                assert p.poll() is None, "the server stopped"
                time.sleep(0.2)
        yield port
    finally:
        p.terminate()
        p.wait(10)


def test_booth_plays_a_round_and_leaves_no_trace(booth):
    folders = [ROOT / "data" / "samples", ROOT / "data" / "out"]
    before = [_snapshot(f) for f in folders]
    assert _get(booth, "/api/me")[1]["booth"] is True
    assert [b["set"] for b in _get(booth, "/api/inboxes")[1]] == ["demo"]       # --all-inboxes changes nothing here
    box = _get(booth, "/api/inbox?set=demo")[1]
    assert box["synthetic"] is True
    run = _shipped_run("demo")
    assert _get(booth, f"/api/result?run={run}")[0] == 200
    for q in QUIZ:
        for d in q["view"]:
            code, body, r = req(booth, "GET", f"/img/demo/clients/{d}")
            assert code == 200 and r.getheader("Content-Type") == "image/jpeg" and len(body) > 10_000
            boxes = _get(booth, f"/api/boxes?run={run}&doc={d}")[1]["boxes"]
            assert len(boxes[q["field"]]["box"]) == 4
    other = next((ROOT / "data" / "heldout" / "clients").rglob("*.jpg")).relative_to(ROOT / "data").as_posix()
    assert req(booth, "GET", f"/img/{other}")[0] == 403
    code, body, _ = post(booth, "/api/demo-export", {"run": run, "decisions": {QUIZ[0]["answer"]: "exclude"}})
    assert code == 200 and json.loads(body)["logged"] is False
    assert post(booth, "/api/review", {"run": run, "doc_id": QUIZ[0]["answer"], "decision": "exclude"})[0] == 403
    assert [_snapshot(f) for f in folders] == before


def test_booth_is_off_unless_asked_for(web):
    port, _, run = web
    assert _get(port, "/api/me")[1]["booth"] is False
    assert post(port, "/api/review", {"run": run, "doc_id": "C01/2026-09/b.jpg", "decision": "confirm"})[0] == 200


# ---------- wording ----------
def test_the_game_has_the_same_words_in_both_languages():
    js = (ROOT / "web/static/i18n.js").read_text(encoding="utf-8")
    zh, en = (js.split(f"Object.assign(I18N.{l}, {{")[1].split("\n});")[0] for l in ("zh", "en"))
    keys = [dict(re.findall(r'\b(g[A-Z]\w*): "((?:[^"\\]|\\.)*)"', part)) for part in (zh, en)]
    assert set(keys[0]) == set(keys[1]) and len(keys[0]) > 30
    for a, b in zip(keys[0].values(), (keys[1][k] for k in keys[0])):
        assert set(re.findall(r"\{\w\}", a)) == set(re.findall(r"\{\w\}", b)), a
        assert not re.search("[!！]", a + b)
