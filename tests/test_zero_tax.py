"""A tax of 0 is never turned into 5%: a printed 0 (exempt, zero-rated), an invoice that prints no tax line (tax inside the
total) and a tax the model missed and filled with 0 are three different things. All documents are SYNTHETIC."""
import json

import pytest

from eval.media_file_check import check_record
from ledger_room import corrections, export, pipeline, rules
from ledger_room import voucher_export as ve
from ledger_room.ocr import Line
from ledger_room.reader import postprocess

CLIENT = {"id": "T01", "name": "試用股份有限公司", "ubn": "30814973", "period": ["2026-09-01", "2026-10-31"]}
CL = {"T01": CLIENT}
DOC = {"doc_id": "T01/2026-09/x.jpg", "client_id": "T01", "month": "2026-09"}
CONFIRM = {DOC["doc_id"]: {"decision": "confirm", "user": "local", "note": ""}}
REPLY = {"type": "triplicate_invoice", "no": "AB12345678", "date": "2026-09-14", "period": None, "seller": "x",
         "seller_ubn": "04595257", "buyer": None, "buyer_ubn": "30814973", "items": [], "note": None, "category": "materials"}
TRIPLICATE = ["三聯式統一發票", "AB-12345678", "115年9月14日", "買受人統一編號 30814973", "蔬菜一批", "賣方統一編號 04595257"]
E_INVOICE = ["電子發票證明聯", "115年09-10月", "AB-12345678", "2026-09-14 10:20:30 格式 25", "隨機碼 1234 總計 12000",
             "賣方 04595257 買方 30814973"]


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)      # the web app always reads strictly


def read(ocr, **reply):
    """OCR lines + the model's reply through the reader's own code and the rules, as a result.json would hold them."""
    lines = [Line(f"L{i + 1}", t, (40, 40 + 40 * i, 400, 70 + 40 * i), .99) for i, t in enumerate(ocr)]
    obj = {**REPLY, **reply}
    f, p, b, x = postprocess(obj, lines)
    if x.get("total_needs_ask"):
        f, p, b, x = postprocess(obj, lines, asked="none")
    ol = [{"id": x.id, "text": x.text, "box": list(x.box), "conf": x.conf} for x in lines]
    return result(f, p, pipeline.to_rule_doc(DOC, f, p, ol, json.dumps(obj, ensure_ascii=False)))


def result(f, p, rd=None):
    rd = rd or pipeline.to_rule_doc(DOC, f, p)
    return {"clients": [CLIENT], "summary": {},
            "docs": [{**DOC, "fields": f, "provenance": p, "boxes": {}, "tax_voucher_kind": rd.tax_voucher_kind}],
            "exceptions": [e.to_dict() for e in rules.run_rules([rd], CL)]}


def fields(**kw):
    f = {"doc_type": "triplicate_invoice", "invoice_no": "AB12345678", "date": "2026-09-14", "seller_ubn": "04595257",
         "buyer_ubn": "30814973", "items": [], "net": 1000, "tax": 50, "total": 1050, **kw}
    return f, {k: "ocr-confirmed" for k in f}


def line(res, review=None):
    r = export.rows(res, review)[0]
    return r["status"], r["tax"], r["tax_type_課稅別"]


def ids(res):
    return [e["rule_id"] for e in res["exceptions"]]


# ---- 1. the paper prints 0: exempt or zero-rated ---------------------------------------------------------------------
@pytest.mark.parametrize("ocr,reply", [
    (TRIPLICATE + ["銷售額合計 12,000", "營業稅 0", "總計 12,000"], {}),
    (E_INVOICE + ["銷售額 12000", "稅額 0", "總計 12000"], {"type": "e_invoice", "period": "115年09-10月"})])
def test_a_printed_zero_stays_zero_and_waits_for_a_person(ocr, reply):
    res = read(ocr, net=12000, tax=0, total=12000, **reply)
    assert res["docs"][0]["fields"]["tax"] == 0
    assert ids(res) == ["ZERO_TAX"]
    assert line(res) == ("HOLD", 0, "")
    # nothing on the photo says which 課稅別 (2 zero-rated or 3 exempt) it is: pressing confirm does not file it as taxable
    assert line(res, CONFIRM) == ("HOLD", 0, "")
    recs, skipped = export.media_records(res, {CLIENT["ubn"]: "123456789"}, include_hold=True)
    assert recs == {} and "課稅別" in skipped[0]["reason"]     # 課稅別 1 with tax 0 would be read as tax-inclusive
    row = ve.rows(res)[0]
    assert (row["稅額"], row["課稅別"], row["狀態"]) == (0, "", "hold")


def test_a_person_can_leave_a_zero_tax_invoice_out():
    res = result(*fields(net=12000, tax=0, total=12000))
    r = export.rows(res, {DOC["doc_id"]: {"decision": "exclude", "user": "local"}})[0]
    assert r["status"] == "NOT_IN_FILE"


def test_a_tax_corrected_to_zero_is_exported_as_zero():
    res = result(*fields(net=11429, tax=571, total=12000))
    fixed = corrections.apply(res, {DOC["doc_id"]: {"tax": {"old": 571, "new": 0, "user": "local"},
                                                    "net": {"old": 11429, "new": 12000, "user": "local"}}})
    assert ids(fixed) == ["ZERO_TAX"] and line(fixed) == ("HOLD", 0, "")


def test_an_older_result_without_the_reason_is_held_too():
    res = result(*fields(net=12000, tax=0, total=12000))
    res["exceptions"] = []
    assert line(res) == ("HOLD", 0, "")


def test_no_input_tax_is_claimed_on_a_zero_tax_invoice():
    d = pipeline.to_rule_doc(DOC, *fields(net=12000, tax=0, total=12000, items=[{"desc": "中秋禮盒"}]))
    assert rules.claimable_input_tax(d, CLIENT) == 0
    assert "S19_NONDEDUCTIBLE" not in {e.rule_id for e in rules.run_rules([d], CL)}     # no tax: nothing to disallow


# ---- 2. the paper prints no tax line: the tax is inside the total --------------------------------------------------------
def test_tax_inside_the_total_is_still_worked_out():
    f, p = fields(doc_type="two_part_register", net=None, tax=None, total=1050)
    res = result(f, {**p, "net": "not-printed", "tax": "not-printed"})
    assert line(res, CONFIRM) == ("READY", 50, "1")
    res["exceptions"] = []
    rec = export.media_records(res, {CLIENT["ubn"]: "123456789"})[0][CLIENT["ubn"]][0]
    assert rec[49:61] == "000000001050" and rec[61] == "1" and rec[62:72] == "0000000000"
    assert check_record(rec, 1, CLIENT["ubn"]) == ([], [])


def test_an_e_invoice_that_prints_only_the_total_gets_net_and_tax_from_it():
    res = read(E_INVOICE, type="e_invoice", period="115年09-10月", net=12000, tax=0, total=12000)
    f = res["docs"][0]["fields"]
    assert (f["net"], f["tax"], f["total"]) == (None, None, 12000)      # the model's 0 is not on the page
    assert ids(res) == ["AMOUNT_MISMATCH"] and line(res) == ("HOLD", 571, "1")
    r = export.rows(res, CONFIRM)[0]
    assert (r["status"], r["net"], r["tax"], r["total"]) == ("READY", 11429, 571, 12000)
    f["buyer_ubn"] = None                    # a consumer invoice claims no tax: the line shows only what is printed
    r = export.rows({**res, "exceptions": []})[0]
    assert (r["status"], r["net"], r["tax"]) == ("NOT_IN_FILE", "", "")
    f["buyer_ubn"] = CLIENT["ubn"]
    recs, skipped = export.media_records(res, {CLIENT["ubn"]: "123456789"}, review=CONFIRM)
    assert skipped == [] and recs[CLIENT["ubn"]][0][49:73] == "000000011429" + "1" + "0000000571" + "1"


# ---- 3. the model missed the tax and filled in 0 ---------------------------------------------------------------------
def test_a_missed_tax_is_stopped_by_the_arithmetic():
    res = read(TRIPLICATE + ["銷售額合計 12,000", "總計 12,600"], net=12000, tax=0, total=12600)
    assert "AMOUNT_MISMATCH" in ids(res) and line(res) == ("HOLD", 0, "")
    assert line(res, CONFIRM) == ("HOLD", 0, "")
    fixed = corrections.apply(res, {DOC["doc_id"]: {"tax": {"old": 0, "new": 600, "user": "local"}}})
    assert "AMOUNT_MISMATCH" not in ids(fixed) and line(fixed, CONFIRM) == ("READY", 600, "1")


def test_a_zero_only_the_model_gave_goes_to_a_person_even_when_it_adds_up():
    # the model took the total for the net: 12,600 + 0 = 12,600 adds up, but nothing on the page says 0
    res = read(TRIPLICATE + ["總計 12,600"], net=12600, tax=0, total=12600)
    assert "ZERO_TAX" in ids(res) and line(res)[0] == "HOLD"


@pytest.mark.parametrize("net,tax,total", [(12000, 0, 21000), (12000, 600, 21000), (12000, 0, 12600)])
def test_amounts_that_do_not_add_up_are_held(net, tax, total):
    res = result(*fields(net=net, tax=tax, total=total))
    assert "AMOUNT_MISMATCH" in ids(res) and line(res)[:2] == ("HOLD", tax)
