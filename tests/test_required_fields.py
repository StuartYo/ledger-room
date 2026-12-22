"""A line goes into the filing only when every field its voucher kind needs is there: "checked OK" on an incomplete voucher
stays on hold and names the missing fields; a photo that could not be read is filed once a person typed the fields in.
All documents are SYNTHETIC."""
import json

import pytest

from ledger_room import corrections, export, pipeline, rules
from tests.test_web_review import CLIENT, web  # noqa: F401  (fixture)
from tests.test_web_security import post, req

UBN = CLIENT["ubn"]
CL = {"C01": {**CLIENT, "policy": {}}}
DOC = "C01/2026-09/a.jpg"
TYPED = {"doc_type": "triplicate_invoice", "invoice_no": "PG66642798", "date": "2026-09-12", "seller_ubn": "04595257",
         "buyer_ubn": UBN, "net": "1410", "tax": "71", "total": "1481"}


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def doc(kind=None, prov=None, **f):
    fields = {"doc_type": "triplicate_invoice", "invoice_no": "AB12345678", "date": "2026-09-14", "seller_ubn": "04595257",
              "buyer_ubn": UBN, "items": [], "net": 1000, "tax": 50, "total": 1050, **f}
    return {"doc_id": DOC, "client_id": "C01", "month": "2026-09", "image": f"heldout/clients/{DOC}", "fields": fields,
            "provenance": {**{k: "ocr-confirmed" for k in fields}, **(prov or {})}, "boxes": {}, "timing": {},
            "tax_voucher_kind": kind}


def result(d):
    rd = pipeline.to_rule_doc(d, d["fields"], d["provenance"])
    rd.tax_voucher_kind = d["tax_voucher_kind"]
    return {"summary": {"n_docs": 1, "set": "heldout"}, "clients": [CL["C01"]], "docs": [d],
            "exceptions": [e.to_dict() for e in rules.run_rules([rd], CL)]}


def unread():
    """What pipeline.audit stores for a photo it could not read."""
    d = {**doc(), "fields": {}, "provenance": {}, "read_failed": {"reason": "read_error", "detail": "OSError"}}
    ex = rules.Exception_(DOC, "C01", "READ_REVIEW", "review", "This document was not read (read_error: OSError); "
                          "check it by eye.", [], confidence="low").to_dict()
    return {"summary": {"n_docs": 1, "set": "heldout"}, "clients": [CL["C01"]], "docs": [d],
            "exceptions": [{**ex, "reason": "read_error", "evidence": []}]}


def decided(res, decision="confirm"):
    return export.rows(res, {DOC: {"decision": decision, "user": "u"}})[0]


CASES = [
    # voucher, what is missing when a person presses "checked OK"
    (doc(invoice_no=None), ["invoice_no"]),
    (doc(net=None), ["net"]),
    (doc(net=None, tax=None), ["net", "tax"]),
    (doc(date=None), ["date"]),
    (doc(seller_ubn=None), ["seller_ubn"]),
    (doc(buyer_ubn=None, buyer_name=CLIENT["name"], prov={"buyer_ubn": "unconfirmed"}), ["buyer_ubn"]),
    (doc(doc_type="e_invoice", tax=None, prov={"tax": "missing"}), ["tax"]),
    (doc(doc_type="two_part_register", net=None, tax=None, total=None), ["total"]),     # 22: the total, no net or tax
    (doc(doc_type="two_part_register", total=None), ["total"]),
    (doc(doc_type=None), ["doc_type"]),
    (doc(doc_type=None, tax=None), ["doc_type", "tax"]),
    (doc("transport_ticket", doc_type="receipt", invoice_no=None, buyer_ubn=None, net=None, tax=None), ["invoice_no"]),
    (doc("transport_ticket", doc_type="receipt", invoice_no="0512345678", buyer_ubn=None, seller_ubn=None, net=None,
         tax=None), ["seller_ubn"]),
    (doc("customs_payment", doc_type="receipt", seller_ubn=None, invoice_no="AB12345678"), ["invoice_no"]),   # 14 needed
    (doc("customs_payment", doc_type="receipt", seller_ubn=None, invoice_no="AA12345678901B", net=None), ["net"]),
]


@pytest.mark.parametrize("d,missing", CASES, ids=[f"{d['tax_voucher_kind'] or d['fields']['doc_type']}-{'-'.join(m)}"
                                                  for d, m in CASES])
@pytest.mark.parametrize("decision", ["confirm", "nondeductible"])
def test_an_incomplete_voucher_stays_on_hold_and_says_what_is_missing(d, missing, decision):
    res = result(d)
    assert export.rows(res)[0]["status"] == "HOLD"                   # it waits for a person in the first place
    assert res["exceptions"]                                         # and the queue, built from the exceptions, shows it
    assert export.missing_fields(res) == {DOC: missing}
    r = decided(res, decision)
    assert r["status"] == "HOLD" and r["review_decision"] == decision
    assert r["note"].startswith("still missing: " + ", ".join(missing))


COMPLETE = [
    doc(), doc(doc_type="e_invoice"),
    doc(doc_type="two_part_register", net=None, tax=None),
    doc("transport_ticket", doc_type="receipt", invoice_no="0512345678", buyer_ubn=None, net=None, tax=None),
    doc("customs_payment", doc_type="receipt", seller_ubn=None, invoice_no="AA12345678901B"),
    doc(doc_type="receipt", invoice_no="R0012345"),                # 載有稅額之其他憑證: any voucher number
]


@pytest.mark.parametrize("d", COMPLETE, ids=[d["tax_voucher_kind"] or d["fields"]["doc_type"] for d in COMPLETE])
def test_a_complete_voucher_can_be_confirmed(d):
    res = result(d)
    assert export.missing_fields(res) == {}
    r = decided(res)
    assert (r["status"], bool(r["format_code_格式代號"]), r["deduction_code_扣抵代號"]) == ("READY", True, "1")


def test_an_expense_receipt_needs_none_of_the_filing_fields():
    res = result(doc(doc_type="receipt", invoice_no=None, seller_ubn=None, buyer_ubn=None, net=None, tax=None))
    assert export.missing_fields(res) == {} and decided(res)["status"] == "NOT_IN_FILE"


def test_an_unreadable_photo_stays_on_hold_until_every_field_is_typed_in():
    res, corr = unread(), {}
    assert decided(res)["status"] == "HOLD"                          # it used to become NOT_IN_FILE without a word
    for n, (f, v) in enumerate(TYPED.items()):
        left = export.missing_fields(corrections.apply(res, {DOC: corr}))[DOC]
        assert f in left
        corr = {**corr, f: {"old": None, "new": corrections.normalize(f, v), "user": "u"}}
    done = corrections.apply(res, {DOC: corr})
    assert export.missing_fields(done) == {} and done["exceptions"] == []
    r = export.rows(done)[0]
    assert (r["status"], r["format_code_格式代號"], r["deduction_code_扣抵代號"], r["net"], r["tax"], r["total"]) == \
        ("READY", "21", "1", 1410, 71, 1481)


def test_the_rules_run_on_a_voucher_typed_in_by_a_person():
    typed = {k: corrections.normalize(k, v) for k, v in TYPED.items()}
    bad = {**typed, "total": 2000}
    res = corrections.apply(unread(), {DOC: {k: {"old": None, "new": v} for k, v in bad.items()}})
    assert [e["rule_id"] for e in res["exceptions"]] == ["AMOUNT_MISMATCH"] and export.rows(res)[0]["status"] == "HOLD"
    # the same invoice photographed twice, one of them unreadable: a duplicate once it is typed in
    two = unread()
    two["docs"].append({**doc(invoice_no=typed["invoice_no"], date=typed["date"], net=1410, tax=71, total=1481),
                        "doc_id": "C01/2026-09/b.jpg"})
    res = corrections.apply(two, {DOC: {k: {"old": None, "new": v} for k, v in typed.items()}})
    assert "DUP_CROSS_MONTH" in {e["rule_id"] for e in res["exceptions"]}


@pytest.mark.parametrize("kind,no,code", [("transport_ticket", "0512345678", "22"), ("customs_payment", "AA12345678901B", "28")])
def test_an_unreadable_ticket_or_customs_certificate_can_be_typed_in(kind, no, code):
    v = {"doc_type": kind, "invoice_no": no, "date": "2026-09-12", "seller_ubn": "04595257", "net": 1000, "tax": 50,
         "total": 1050}
    corr = {k: {"old": None, "new": corrections.normalize(k, x, kind)} for k, x in v.items()}
    res = corrections.apply(unread(), {DOC: corr})
    r = decided(res)
    assert (r["status"], r["format_code_格式代號"], r["tax"]) == ("READY", code, 50)


def test_the_voucher_kind_can_be_corrected():
    n = corrections.normalize
    assert n("doc_type", "e_invoice") == "e_invoice"
    for bad in ("invoice", "x" * 10):
        with pytest.raises(corrections.Invalid) as e:
            n("doc_type", bad)
        assert e.value.code == "doc_type"
    # the reader took a two-part invoice for a plain receipt: format 22 once the kind is right
    res = result(doc(doc_type="receipt", net=None, tax=None))
    assert export.rows(res)[0]["status"] == "NOT_IN_FILE"
    res = corrections.apply(res, {DOC: {"doc_type": {"old": "receipt", "new": "two_part_register"}}})
    assert decided(res)["format_code_格式代號"] == "22" and decided(res)["status"] == "READY"
    # and a ticket that is really an invoice is no longer counted as 5/105 of the total
    res = result(doc("transport_ticket", doc_type="receipt"))
    res = corrections.apply(res, {DOC: {"doc_type": {"old": "receipt", "new": "triplicate_invoice"}}})
    r = export.rows(res)[0]
    assert (r["status"], r["format_code_格式代號"], r["tax"]) == ("READY", "21", 50)
    assert "TRANSPORT_TICKET" not in {e["rule_id"] for e in res["exceptions"]}


def test_voucher_numbers_are_checked_against_their_kind():
    n = corrections.normalize
    assert n("invoice_no", "05-1234 5678", "transport_ticket") == "0512345678"
    assert n("invoice_no", "aa12345678901b", "customs_payment") == "AA12345678901B"
    for v, kind, code in (("0512345678", "e_invoice", "invoice_no"), ("0512345678", None, "invoice_no"),
                          ("12345678901", "transport_ticket", "voucher_no"), ("AB12345678", "customs_payment", "customs_no")):
        with pytest.raises(corrections.Invalid) as e:
            n("invoice_no", v, kind)
        assert e.value.code == code


# ---- the web app -------------------------------------------------------------------------------------------------------
def _get(port, path):
    code, body, _ = req(port, "GET", path)
    return code, json.loads(body)


def _post(port, path, obj):
    code, body, _ = post(port, path, obj)
    return code, json.loads(body)


def test_web_confirm_is_refused_until_the_missing_field_is_typed_in(web):  # noqa: F811
    port, out, run = web
    rdir = out / "runs" / run
    (rdir / "result.json").write_text(json.dumps(result(doc(invoice_no=None)), ensure_ascii=False), encoding="utf-8")
    assert _get(port, f"/api/review?run={run}")[1]["missing"] == {DOC: ["invoice_no"]}
    for decision in ("confirm", "nondeductible"):
        code, r = _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": decision})
        assert (code, r["code"], r["missing"]) == (409, "missing_fields", ["invoice_no"])
    assert _get(port, f"/api/review?run={run}")[1]["decisions"] == {}
    assert not (rdir / "review.jsonl").exists()                      # refused: nothing on record
    code, r = _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": "invoice_no", "value": "AB12345678"})
    assert code == 200 and r["status"] == "READY" and r["missing"] == []
    assert _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": "confirm"})[0] == 200
    # clearing the field again: the earlier confirm no longer counts as decided
    assert _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": "invoice_no", "value": ""})[1]["status"] == "HOLD"
    st = _get(port, f"/api/review?run={run}")[1]
    assert st["decisions"] == {} and st["status"][DOC] == "HOLD" and st["missing"] == {DOC: ["invoice_no"]}
    # leaving it out needs no field
    assert _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": "exclude"})[0] == 200


def test_web_an_unreadable_ticket_is_typed_in_kind_first(web):  # noqa: F811
    port, out, run = web
    (out / "runs" / run / "result.json").write_text(json.dumps(unread(), ensure_ascii=False), encoding="utf-8")
    code, r = _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": "confirm"})
    assert code == 409 and r["missing"][0] == "doc_type"
    fix = lambda f, v: _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": f, "value": v})  # noqa: E731
    assert fix("invoice_no", "0512345678")[1]["code"] == "invoice_no"       # kind unknown: an invoice number is expected
    assert fix("doc_type", "ticket")[1]["code"] == "doc_type"
    for f, v in (("doc_type", "transport_ticket"), ("invoice_no", "0512345678"), ("date", "115/09/12"), ("seller_ubn", "04595257")):
        code, r = fix(f, v)
        assert code == 200 and r["status"] == "HOLD" and r["missing"], f
    r = fix("total", "1,050")[1]
    assert r["missing"] == [] and r["status"] == "READY"


def test_web_a_receipt_taken_for_a_ticket_can_be_corrected_and_restored(web):  # noqa: F811
    """The reader says "receipt" and the printed words say "ticket": the type shown and corrected is the ticket."""
    port, out, run = web
    ticket = doc("transport_ticket", doc_type="receipt", invoice_no="0512345678", buyer_ubn=None, net=None, tax=None)
    (out / "runs" / run / "result.json").write_text(json.dumps(result(ticket), ensure_ascii=False), encoding="utf-8")
    assert _get(port, f"/api/review?run={run}")[1]["status"] == {DOC: "READY"}
    code, r = _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": "doc_type", "value": "receipt"})
    assert (code, r["changed"], r["machine"], r["value"], r["status"]) == \
        (200, True, "transport_ticket", "receipt", "NOT_IN_FILE")            # no 5/105 of the total claimed any more
    code, r = _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": "doc_type", "revert": True})
    assert (r["value"], r["corrections"], r["status"]) == ("transport_ticket", {}, "READY")
