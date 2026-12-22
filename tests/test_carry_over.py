"""A new check of the same inbox keeps what a person typed together with the decision, as long as the photo and the
machine's reading are the ones the person saw. All SYNTHETIC."""
import csv
import io
import json

import pytest

from ledger_room import corrections, export, pipeline
from tests.test_required_fields import DOC, TYPED, _get, _post, doc, result, unread
from tests.test_web_review import web  # noqa: F401  (fixture)
from tests.test_web_security import req
from web import server

FIRST, SECOND, THIRD = (f"heldout-20261109-{h}0000-aaaa-live" for h in ("10", "11", "12"))
BAD = dict(net=1000, tax=50, total=1500)            # the total is misread: AMOUNT_MISMATCH


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def check(out, run, res, sha="s1"):
    """A finished check as run_job leaves it: result.json, the photo's hash in the audit log, then the carry-over."""
    d = out / "runs" / run
    d.mkdir(parents=True)
    (d / "result.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    (d / "audit_log.jsonl").write_text(json.dumps({"event": "doc_read", "doc_id": DOC, "sha256": sha}) + "\n", encoding="utf-8")
    return server.carry_over_decisions("heldout", run, res)


def fix(port, run, field, value):
    code, r = _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": field, "value": value})
    assert code == 200, r


def decide(port, run, decision="confirm"):
    code, r = _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": decision})
    assert code == 200, r


def line(port, run):
    code, body, _ = req(port, "GET", f"/api/export?run={run}")
    assert code == 200
    r = next(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    return r["status"], r["net"], r["tax"], r["total"]


def test_a_corrected_and_confirmed_voucher_exports_the_same_after_a_new_check(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    fix(port, FIRST, "tax", "100")
    fix(port, FIRST, "net", "1400")
    decide(port, FIRST)
    before = line(port, FIRST)
    assert check(out, SECOND, result(doc(**BAD))) == 1
    assert line(port, SECOND) == before and before[1:] == ("1400", "100", "1500")
    log = [json.loads(x) for x in (out / "runs" / SECOND / "review.jsonl").read_text(encoding="utf-8").splitlines()]
    c = next(e for e in log if e["event"] == "correct" and e["field"] == "tax")
    assert (c["old"], c["new"], c["role"], c["carried_from"], c["user"]) == (50, 100, "carried over", FIRST, "local")
    # and once more: the third check takes it from the second
    assert check(out, THIRD, result(doc(**BAD))) == 1 and line(port, THIRD) == before


def test_a_field_changed_twice_keeps_the_last_value(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    for v in ("1060", "1050"):
        fix(port, FIRST, "total", v)
    decide(port, FIRST)
    assert check(out, SECOND, result(doc(**BAD))) == 1
    assert server.corrections_of(SECOND)[DOC]["total"]["new"] == 1050
    assert line(port, SECOND) == ("READY", "1000", "50", "1050")


def test_a_reverted_change_is_not_brought_back(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    fix(port, FIRST, "total", "1050")
    assert _post(port, "/api/correct", {"run": FIRST, "doc_id": DOC, "field": "total", "revert": True})[0] == 200
    decide(port, FIRST)                                              # the reading stands: checked against the paper
    assert check(out, SECOND, result(doc(**BAD))) == 1
    assert server.corrections_of(SECOND) == {} and line(port, SECOND) == ("READY", "1000", "50", "1500")


def test_corrections_without_a_decision_are_kept_too(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    fix(port, FIRST, "total", "1050")                                # nothing left to decide
    assert line(port, FIRST)[0] == "READY"
    assert check(out, SECOND, result(doc(**BAD))) == 0
    assert line(port, SECOND) == ("READY", "1000", "50", "1050")


def test_a_photo_typed_in_by_hand_stays_typed_in(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, unread())
    for f, v in TYPED.items():
        fix(port, FIRST, f, v)
    check(out, SECOND, unread())
    assert line(port, SECOND) == line(port, FIRST) == ("READY", "1410", "71", "1481")


@pytest.mark.parametrize("now", [1800, 1050])
def test_another_reading_of_the_corrected_field_is_decided_again(web, now):  # noqa: F811
    """The person typed 1050 over a reading of 1500; this time the machine reads something else."""
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    fix(port, FIRST, "total", "1050")
    decide(port, FIRST)
    assert check(out, SECOND, result(doc(net=1000, tax=50, total=now))) == 0
    st = _get(port, f"/api/review?run={SECOND}")[1]
    assert st["corrections"] == {} and st["decisions"] == {}
    if now == 1050:         # the machine now agrees with the person: nothing to ask
        assert st["status"][DOC] == "READY"
    else:
        assert st["status"][DOC] == "HOLD"


def test_a_new_reading_that_looks_fine_still_waits_for_a_person(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(invoice_no="AB12345670")))
    fix(port, FIRST, "invoice_no", "AB12345678")
    assert check(out, SECOND, result(doc(invoice_no="AB12345676"))) == 0      # no rule would stop this one
    st = _get(port, f"/api/review?run={SECOND}")[1]
    assert st["status"][DOC] == "HOLD" and st["corrections"] == {}
    e = _get(port, f"/api/result?run={SECOND}")[1]["exceptions"][0]
    assert (e["rule_id"], e["evidence_fields"]) == ("READ_REVIEW", ["invoice_no"]) and "AB12345678" in e["message"]
    fix(port, SECOND, "invoice_no", "AB12345678")
    decide(port, SECOND)
    assert line(port, SECOND)[0] == "READY"


def test_another_reading_of_any_field_is_decided_again(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    decide(port, FIRST)
    assert check(out, SECOND, result(doc(net=1000, tax=50, total=1600))) == 0      # the same rule, another amount
    assert line(port, SECOND)[0] == "HOLD"


def test_a_replaced_photo_starts_from_nothing(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    fix(port, FIRST, "total", "1050")
    decide(port, FIRST)
    assert check(out, SECOND, result(doc(**BAD)), sha="s2") == 0
    assert server.corrections_of(SECOND) == {} and line(port, SECOND) == ("HOLD", "1000", "50", "1500")


@pytest.mark.parametrize("decision,status", [("exclude", "NOT_IN_FILE"), ("nondeductible", "READY")])
def test_the_other_decisions_come_along_with_the_corrections(web, decision, status):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc()))                                 # nothing to stop it as read
    fix(port, FIRST, "tax", "60")
    decide(port, FIRST, decision)
    check(out, SECOND, result(doc()))
    assert line(port, SECOND) == line(port, FIRST) and line(port, SECOND)[0] == status


def test_a_decision_taken_back_is_not_found_in_an_older_check(web):  # noqa: F811
    port, out, _ = web
    check(out, FIRST, result(doc(**BAD)))
    decide(port, FIRST)
    assert check(out, SECOND, result(doc(**BAD))) == 1
    decide(port, SECOND, "undo")
    assert check(out, THIRD, result(doc(**BAD))) == 0 and line(port, THIRD)[0] == "HOLD"


def test_a_rejected_agent_fix_stays_rejected(web):  # noqa: F811
    port, out, _ = web

    def with_agent():
        res = result(doc(net=1000, tax=50, total=1050))
        res["docs"][0]["agent"] = {"status": "verified", "accepted": {"total": 1050}, "machine": {"total": 1500},
                                   "machine_prov": {"total": "model-only"},
                                   "held_exceptions": result(doc(**BAD))["exceptions"]}
        return res
    check(out, FIRST, with_agent())
    assert _post(port, "/api/agent-override", {"run": FIRST, "doc_id": DOC, "action": "reject"})[0] == 200
    fix(port, FIRST, "net", "1429")
    fix(port, FIRST, "tax", "71")
    decide(port, FIRST)
    assert line(port, FIRST) == ("READY", "1429", "71", "1500")
    assert check(out, SECOND, with_agent()) == 1
    assert line(port, SECOND) == line(port, FIRST)
