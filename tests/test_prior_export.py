"""An invoice already claimed in another period is held: found in an earlier media file (data/filed) or in an earlier
export of this program. Exporting the same period again never makes an invoice its own duplicate. All SYNTHETIC."""
import json

import pytest

from ledger_room import corrections, export, period_check, pipeline
from tests.test_required_fields import _get, _post, doc, result
from tests.test_web_review import CLIENT, web  # noqa: F401  (fixture)
from tests.test_web_security import req
from web import server

UBN = CLIENT["ubn"]
A, B = "C01/2026-09/a.jpg", "C01/2026-09/b.jpg"
SEP, NOV = ["2026-09-01", "2026-10-31"], ["2026-11-01", "2026-12-31"]


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def two(period, set_name="heldout", b_no="CD87654321"):
    """Two clean invoices, checked the way the web app does (period check included)."""
    res = result(doc())
    second = {**doc(invoice_no=b_no, net=2000, tax=100, total=2100), "doc_id": B}
    res["docs"].append(second)
    res["clients"] = [{**CLIENT, "period": period, "policy": {}}]
    res["summary"]["set"] = set_name
    res["period_check"] = period_check.check_period(res["clients"], paper=res)
    return res


def save(out, run, res):
    d = out / "runs" / run
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return run


def status(res):
    return {r["doc_id"][-5]: r["status"] for r in export.rows(res)}


def download(port, run):
    code, body, _ = req(port, "GET", f"/api/export?run={run}")
    assert code == 200
    return body.decode("utf-8-sig")


def exported_status(text):
    import csv
    import io
    return {r["doc_id"][-5]: r["status"] for r in csv.DictReader(io.StringIO(text))}


# ---- an earlier media file (data/filed) ----------------------------------------------------------------------------------
def test_an_invoice_in_an_earlier_filing_is_held_in_the_export(tmp_path):
    res = result(doc())
    rec = export.media_record(fmt="21", tax_reg_no="123456789", serial=1, date="2026-08-14", buyer_ubn=UBN,
                              seller_ubn="04595257", voucher_no="AB12345678", amount=1000, tax=50, deduction="1")
    f = tmp_path / "filed" / UBN / "115-07_08" / f"{UBN}.TXT"
    f.parent.mkdir(parents=True)
    f.write_text(rec + "\r\n", encoding="ascii")
    res["period_check"] = period_check.check_period(res["clients"], paper=res, filed_root=tmp_path / "filed",
                                                    platform_root=tmp_path / "none")
    assert [e["rule_id"] for e in res["period_check"]["exceptions"]] == ["DUP_PRIOR_FILING"]
    r = export.rows(res)[0]
    assert r["status"] == "HOLD" and "DUP_PRIOR_FILING" in r["exceptions"] and "DUP_PRIOR_FILING" in r["note"]
    assert export.media_records(res, {UBN: "123456789"}) == ({}, [])
    # a person who has checked the paper can still file it
    assert export.rows(res, {A: {"decision": "confirm", "user": "u"}})[0]["status"] == "READY"


def test_a_date_before_the_period_alone_stays_a_reminder():
    res = result(doc(date="2026-08-14"))
    res["period_check"] = period_check.check_period(res["clients"], paper=res)
    assert [(e["rule_id"], e["severity"]) for e in res["exceptions"]] == [("PERIOD_MISMATCH", "warning")]
    assert export.rows(res)[0]["status"] == "READY"                  # a deferred claim is allowed (Art. 29)


# ---- this program's own exports ------------------------------------------------------------------------------------------
def test_the_next_period_recognises_what_was_exported(web):  # noqa: F811
    port, out, _ = web
    r1 = save(out, "heldout-20261101-100000-aaaa-live", two(SEP))
    assert exported_status(download(port, r1)) == {"a": "READY", "b": "READY"}
    nxt = two(NOV)                                                    # the same invoices handed in again
    assert status(nxt) == {"a": "HOLD", "b": "HOLD"}
    e = nxt["period_check"]["exceptions"][0]
    assert e["rule_id"] == "DUP_PRIOR_FILING" and "2026-09-01" in e["message"] and e["doc_id"] == A
    # another seller's invoice with the same number is another invoice
    other = two(NOV)
    other["docs"][0]["fields"]["seller_ubn"] = "22099131"
    other["period_check"] = period_check.check_period(other["clients"], paper={**other, "period_check": None})
    assert status(other) == {"a": "READY", "b": "HOLD"}


def test_the_same_period_can_be_exported_again(web):  # noqa: F811
    port, out, _ = web
    r1 = save(out, "heldout-20261101-100000-aaaa-live", two(SEP))
    download(port, r1)
    assert exported_status(download(port, r1)) == {"a": "READY", "b": "READY"}
    assert status(two(SEP)) == {"a": "READY", "b": "READY"}           # a new check of the same period
    # b is taken out and the period exported again: only the last export counts, b can be claimed next period
    assert _post(port, "/api/review", {"run": r1, "doc_id": B, "decision": "defer"})[0] == 200
    assert exported_status(download(port, r1)) == {"a": "READY", "b": "NOT_IN_FILE"}
    assert status(two(NOV)) == {"a": "HOLD", "b": "READY"}
    # everything taken out: nothing of that period is left on record
    assert _post(port, "/api/review", {"run": r1, "doc_id": A, "decision": "exclude"})[0] == 200
    download(port, r1)
    assert status(two(NOV)) == {"a": "READY", "b": "READY"}


def test_only_lines_that_went_into_the_file_are_remembered(web):  # noqa: F811
    port, out, _ = web
    res = two(SEP)
    res["docs"][0]["fields"]["total"] = 9999                          # does not add up: held, not filed
    res["exceptions"] = [{**e, "doc_id": A} for e in result(doc(total=9999))["exceptions"]]
    r1 = save(out, "heldout-20261101-100000-aaaa-live", res)
    assert exported_status(download(port, r1)) == {"a": "HOLD", "b": "READY"}
    assert status(two(NOV)) == {"a": "READY", "b": "HOLD"}


def test_a_demo_export_is_not_remembered(web, monkeypatch):  # noqa: F811
    port, out, _ = web
    monkeypatch.setattr(server, "run_is_synthetic", lambda run, res: True)
    r1 = save(out, "heldout-20261101-100000-aaaa-live", two(SEP))
    code, r = _post(port, "/api/demo-export", {"run": r1, "decisions": {}})
    assert code == 200 and r["counts"] == {"READY": 2}
    assert not (out / "runs" / r1 / "review.jsonl").exists()
    assert status(two(NOV)) == {"a": "READY", "b": "READY"}


def test_a_ticket_claimed_twice_is_recognised_by_its_own_number(web):  # noqa: F811
    port, out, _ = web

    def ticket(period):
        res = result(doc("transport_ticket", doc_type="receipt", invoice_no="0512345678", buyer_ubn=None, net=None, tax=None))
        res["clients"] = [{**CLIENT, "period": period, "policy": {}}]
        res["period_check"] = period_check.check_period(res["clients"], paper=res)
        return res
    download(port, save(out, "heldout-20261101-100000-aaaa-live", ticket(SEP)))
    assert status(ticket(NOV)) == {"a": "HOLD"}


def test_a_corrected_number_is_compared_with_the_earlier_exports(web):  # noqa: F811
    port, out, _ = web
    download(port, save(out, "heldout-20261101-100000-aaaa-live", two(SEP)))
    nxt = two(NOV, b_no="CD87654327")                                 # misread: not recognised as the earlier one
    assert status(nxt) == {"a": "HOLD", "b": "READY"}
    fixed = corrections.apply(nxt, {B: {"invoice_no": {"old": "CD87654327", "new": "CD87654321", "user": "u"}}})
    assert status(fixed) == {"a": "HOLD", "b": "HOLD"}
    # and the other way round: a misread number that happened to match is cleared by correcting it
    fixed = corrections.apply(nxt, {A: {"invoice_no": {"old": "AB12345678", "new": "AB12345679", "user": "u"}}})
    assert status(fixed) == {"a": "READY", "b": "READY"}


def test_an_export_made_after_the_check_is_seen_too(web):  # noqa: F811
    """Both periods checked first, exported afterwards: the second export still stops the invoices of the first."""
    port, out, _ = web
    r1 = save(out, "heldout-20261101-100000-aaaa-live", two(SEP))
    r2 = save(out, "main-20261101-100500-bbbb-live", two(NOV, "main"))
    assert _post(port, "/api/review", {"run": r2, "doc_id": B, "decision": "confirm"})[0] == 200
    server.review_log(r1).add("export", user="local", counts={}, set="heldout",
                              filed={UBN: {"period": SEP, "vouchers": [["AB12345678", "04595257"], ["CD87654321", "04595257"]]}})
    p = out / "runs" / r1 / "review.jsonl"                             # exported after b was confirmed
    e = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**e, "ts": "2099-01-01T00:00:00+08:00"}) + "\n", encoding="utf-8")
    st = _get(port, f"/api/review?run={r2}")[1]
    assert st["status"] == {A: "HOLD", B: "HOLD"} and st["decisions"] == {}
    assert {x["rule_id"] for x in _get(port, f"/api/result?run={r2}")[1]["exceptions"]} == {"DUP_PRIOR_FILING"}
    assert exported_status(download(port, r2)) == {"a": "HOLD", "b": "HOLD"}
