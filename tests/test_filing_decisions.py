"""What a decision may do to the tax file: nothing the paper, the law or the other vouchers contradict. Each case was
found by reading an exported file next to its vouchers. All SYNTHETIC."""
import csv
import io
import json

import pytest

from ledger_room import corrections, export, filing_sheet, pipeline, rules
from ledger_room.pipeline import AuditLog
from tests.test_carry_over import FIRST, SECOND, check, decide
from tests.test_period_check import firm  # noqa: F401  (fixture)
from tests.test_required_fields import CL, DOC, _get, _post, doc, result
from tests.test_web_review import web  # noqa: F401  (fixture)
from tests.test_web_security import req


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def ids(res):
    return {e["rule_id"]: e for e in res["exceptions"]}


def row(res, decision=None, **more):
    return export.rows(res, {DOC: {"decision": decision, "user": "u", **more}} if decision else {})[0]


def sheet(res, rows):
    head, *body = filing_sheet.table(res, rows)
    return [dict(zip(head, x)) for x in body]


# ---- the buyer's tax ID ----

def test_a_buyer_number_that_was_not_read_waits_for_a_person():
    res = result(doc(buyer_ubn=None, prov={"buyer_ubn": "missing"}))
    assert ids(res)["BUYER_PRESUMED"]["severity"] == "hold" and row(res)["status"] == "HOLD"
    x = sheet(res, export.rows(res, {}))[0]
    assert x["結果（記帳士請再確認）"] == "還沒決定" and "買方統一編號讀不到" in x["備註"]


def test_a_person_who_says_there_is_none_makes_it_an_expense():
    res = result(doc(buyer_ubn=None, prov={"buyer_ubn": "person"}))
    assert "BUYER_PRESUMED" not in ids(res) and row(res)["status"] == "NOT_IN_FILE"
    assert "沒有買方統一編號" in str(sheet(res, export.rows(res, {}))[0])


def test_a_buyer_number_read_without_certainty_is_not_given_up_as_another_companys():
    res = result(doc(buyer_ubn="00501503", prov={"buyer_ubn": "unconfirmed"}))
    assert row(res)["status"] == "HOLD" and "00501503" in sheet(res, export.rows(res, {}))[0]["備註"]
    assert row(result(doc(buyer_ubn="00501503")))["status"] == "NOT_IN_FILE"        # read for certain: not this client's


@pytest.mark.parametrize("decision", ["confirm", "nondeductible"])
def test_a_buyer_number_that_is_not_the_clients_cannot_be_filed_as_it_is(web, decision):  # noqa: F811
    """The page would count it as filed while the file left it out: it is corrected, or left out."""
    port, out, _ = web
    res = result(doc(buyer_ubn="00501503", prov={"buyer_ubn": "unconfirmed"}))
    assert export.missing_fields(res) == {DOC: ["buyer"]} and row(res, decision)["status"] == "HOLD"
    check(out, FIRST, res)
    code, r = _post(port, "/api/review", {"run": FIRST, "doc_id": DOC, "decision": decision})
    assert (code, r["missing"]) == (409, ["buyer"])
    decide(port, FIRST, "exclude")


# ---- a tax Art. 19 may forbid ----

def test_the_tax_is_claimed_only_when_the_person_said_what_it_was_for(web):  # noqa: F811
    port, out, _ = web
    res = result(doc(items=[{"desc": "紅酒", "qty": 1, "amount": 1000}]))
    assert "S19_NONDEDUCTIBLE" in ids(res)
    assert row(res, "confirm")["deduction_code_扣抵代號"] == "3"
    assert row(res, "confirm", art19=True)["deduction_code_扣抵代號"] == "1"
    check(out, FIRST, res)
    code, r = _post(port, "/api/review", {"run": FIRST, "doc_id": DOC, "decision": "confirm"})
    assert (code, r["code"]) == (409, "art19")
    code, r = _post(port, "/api/review", {"run": FIRST, "doc_id": DOC, "decision": "confirm", "art19": True})
    assert code == 200
    body = req(port, "GET", f"/api/export?run={FIRST}")[1].decode("utf-8-sig")
    assert next(csv.DictReader(io.StringIO(body)))["deduction_code_扣抵代號"] == "1"
    assert check(out, SECOND, res) == 1                 # the answer comes along with the decision to the next check
    body = req(port, "GET", f"/api/export?run={SECOND}")[1].decode("utf-8-sig")
    assert next(csv.DictReader(io.StringIO(body)))["deduction_code_扣抵代號"] == "1"


@pytest.mark.parametrize("item,repair", [("小客車維修費", True), ("自用小客車一輛", False)])
def test_repairing_a_car_is_a_question_and_buying_one_is_not(item, repair):
    e = ids(result(doc(items=[{"desc": item, "qty": 1, "amount": 1000}])))["S19_NONDEDUCTIBLE"]
    assert (e["severity"] == "warning") is repair and bool((e.get("params") or {}).get("repair")) is repair
    assert any("800453828" in c["label"] for c in e["citations"]) is repair


# ---- tickets ----

@pytest.mark.parametrize("text,far", [("中華航空 電子機票 桃園 東京", True), ("台灣高鐵 車票 台中 台北", False), ("台馬之星 船票 基隆 南竿", True)])
def test_an_air_or_ship_ticket_waits_until_someone_has_looked_at_the_route(text, far):
    d = doc("transport_ticket", doc_type="receipt", invoice_no="0512345678", buyer_ubn=None, net=None, tax=None, total=2100)
    d["air_or_sea"] = rules.air_or_sea(text)
    res = {**result(d)}
    res["exceptions"] = [e.to_dict() for e in rules.run_rules(corrections._rule_docs(res), CL)]
    assert ids(res)["TRANSPORT_TICKET"]["severity"] == ("hold" if far else "warning")
    r = row(res)
    assert r["status"] == ("HOLD" if far else "READY")
    assert ("從離島出發的票沒有" in sheet(res, [r])[0]["備註"]) is far


# ---- dates and voided invoices ----

@pytest.mark.parametrize("day,kind,fileable", [("2026-11-02", "late", False), ("2015-03-02", "old", False), ("2026-08-30", "early", True),
                                               ("2016-11-01", "early", True)])
def test_a_date_the_law_does_not_allow_in_this_period_cannot_be_filed(day, kind, fileable):
    res = result(doc(date=day))
    assert ids(res)["PERIOD_MISMATCH"]["params"]["kind"] == kind
    r = row(res, "confirm")
    assert (r["status"] == "READY") is fileable and (export.missing_fields(res).get(DOC) == ["period"]) is not fileable
    assert row(res, "defer")["status"] != "READY"


def test_an_invoice_the_platform_calls_void_cannot_be_filed():
    res = result(doc())
    res["exceptions"] = [{"doc_id": DOC, "client_id": "C01", "rule_id": "VOID_ON_PLATFORM", "severity": "high"}]
    assert row(res, "confirm")["status"] == "HOLD" and export.missing_fields(res) == {DOC: ["void"]}
    assert "沒有作廢的發票" in sheet(res, export.rows(res, {DOC: {"decision": "confirm", "user": "u"}}))[0]["備註"]


# ---- a decision lasts as long as what it was made on ----

def test_next_period_is_said_again_in_the_next_period(web):  # noqa: F811
    port, out, _ = web
    res = result(doc(date="2026-11-02"))
    check(out, FIRST, res)
    decide(port, FIRST, "defer")
    later = json.loads(json.dumps(result(doc(date="2026-11-02"))))
    later["clients"][0]["period"] = ["2026-11-01", "2026-12-31"]
    assert check(out, SECOND, later) == 0               # in its own period it is an ordinary voucher again


def checked(res, **client):
    """The same vouchers checked again after the client's settings changed."""
    r = json.loads(json.dumps(res))
    r["clients"][0].update(client)
    r["exceptions"] = [e.to_dict() for e in rules.run_rules(corrections._rule_docs(r), {k: {**v, **client} for k, v in CL.items()})]
    return r


def filed(port, run):
    body = req(port, "GET", f"/api/export?run={run}")[1].decode("utf-8-sig")
    r = next(csv.DictReader(io.StringIO(body)))
    return r["status"], r["deduction_code_扣抵代號"], r["review_decision"]


LIMIT, HIGHER, NEXT = {"policy": {"any": 500}}, {"policy": {"any": 5000}}, {"period": ["2026-11-01", "2026-12-31"]}


@pytest.mark.parametrize("day,first,then", [("2026-08-20", {}, NEXT), ("2026-09-20", {}, NEXT), ("2026-11-02", {}, NEXT),
                                            ("2026-09-20", LIMIT, HIGHER), ("2026-09-20", LIMIT, {**LIMIT, **NEXT})])
def test_a_voucher_left_out_stays_out_when_the_settings_change(web, day, first, then):  # noqa: F811
    port, out, _ = web
    res = checked(result(doc(date=day)), **first)
    check(out, FIRST, res)
    decide(port, FIRST, "exclude")
    assert check(out, SECOND, checked(res, **then)) == 1
    assert filed(port, SECOND)[0::2] == ("NOT_IN_FILE", "exclude")


@pytest.mark.parametrize("then", [HIGHER, {**LIMIT, **NEXT}])
def test_a_tax_given_up_is_not_claimed_when_the_settings_change(web, then):  # noqa: F811
    port, out, _ = web
    res = checked(result(doc()), **LIMIT)
    assert "OVER_LIMIT" in ids(res)
    check(out, FIRST, res)
    decide(port, FIRST, "nondeductible")
    assert check(out, SECOND, checked(res, **then)) == 1
    assert filed(port, SECOND) == ("READY", "3", "nondeductible")


def test_a_voucher_left_out_as_a_duplicate_is_decided_again_once_it_is_none(web):  # noqa: F811
    port, out, _ = web
    a, b = doc(), doc()
    a["doc_id"] = "C01/2026-08/a.jpg"
    two = checked({**result(b), "docs": [a, b]})
    assert "DUP_CROSS_MONTH" in {e["rule_id"] for e in two["exceptions"] if e["doc_id"] == DOC}
    check(out, FIRST, two)
    decide(port, FIRST, "exclude")
    assert check(out, SECOND, checked({**two, "docs": [b]})) == 0            # the other photo is gone: this one counts
    assert filed(port, SECOND) == ("READY", "1", "")


@pytest.mark.parametrize("day", ["2026-09-03", "2026-09-14"])         # the same day and amount: a possible duplicate from the start
def test_a_voucher_that_became_a_duplicate_is_decided_again(web, day):  # noqa: F811
    port, out, _ = web
    a, b = doc(invoice_no="AB12345670", prov={"invoice_no": "unconfirmed"}), doc(date=day, prov={"total": "unconfirmed"})
    b["doc_id"] = "C01/2026-10/b.jpg"
    two = {**result(a), "docs": [a, b]}
    two["exceptions"] = [e.to_dict() for e in rules.run_rules(corrections._rule_docs(two), CL)]
    check(out, FIRST, two)
    assert _post(port, "/api/review", {"run": FIRST, "doc_id": b["doc_id"], "decision": "confirm"})[0] == 200
    assert b["doc_id"] in _get(port, f"/api/review?run={FIRST}")[1]["decisions"]
    code, r = _post(port, "/api/correct", {"run": FIRST, "doc_id": DOC, "field": "invoice_no", "value": "AB12345678"})
    assert code == 200, r                               # a.jpg was misread: it is the same invoice as b.jpg
    assert b["doc_id"] not in _get(port, f"/api/review?run={FIRST}")[1]["decisions"]


# ---- the lines of the platform download ----

def test_what_was_decided_on_a_platform_line_is_in_the_file(firm):  # noqa: F811
    from tests.test_period_check import CLIENTS
    res = {"clients": list(CLIENTS.values()), "docs": [], "exceptions": [], "period_check": firm}
    rows = {r["doc_id"].split("/")[-1]: r for r in export.platform_rows(res)}
    assert (rows["AA00000002"]["status"], rows["AA00000006"]["status"]) == ("HOLD", "NOT_IN_FILE")
    assert rows["AA00000006"]["total"] == 6300 and "AA00000001" not in rows
    undecided = {r["發票號碼"]: r for r in sheet(res, export.reviewed_rows(res, {}))}["AA00000006"]["備註"]
    assert "請確認平台檔案裡這張的扣抵代號" in undecided and "先填代號 3" not in undecided       # nothing was changed there yet
    dec = {f"A/platform/{n}": {"decision": k, "user": "u"} for n, k in (("AA00000002", "exclude"), ("AA00000006", "nondeductible"))}
    text = export.reviewed_csv_text(res, dec)
    got = {r["invoice_no"]: r for r in csv.DictReader(io.StringIO(text.lstrip("﻿")))}
    assert got["AA00000002"]["review_decision"] == "exclude" and got["AA00000006"]["deduction_code_扣抵代號"] == "3"
    assert not any(r["status"] == "READY" for r in got.values())                    # never entered a second time
    x = {r["發票號碼"]: r for r in sheet(res, export.reviewed_rows(res, dec))}
    assert "從平台檔案裡拿掉" in x["AA00000002"]["備註"] and "扣抵代號改成 3" in x["AA00000006"]["備註"]
    assert x["AA00000006"]["結果（記帳士請再確認）"] == "電子發票平台"


# ---- the total of small receipts ----

def test_a_receipt_left_out_is_not_in_the_period_total():
    d = doc(doc_type="receipt", invoice_no=None, buyer_ubn=None, net=None, tax=None, total=800)
    d["small_business_receipt"] = True
    res = result(d)
    n = lambda review=None: sum(s["small_business_receipts_total"] for s in export.period_summary(res, review))      # noqa: E731
    assert n() == 800 and n({DOC: {"decision": "confirm"}}) == 800
    assert n({DOC: {"decision": "exclude"}}) == 0 and n({DOC: {"decision": "defer"}}) == 0


# ---- what the file says about a number that looks wrong ----

def test_the_file_says_why_a_number_is_doubted():
    res = result(doc(seller_ubn="04595258"))
    assert "賣方統一編號 04595258 不合編碼規則" in sheet(res, export.rows(res, {DOC: {"decision": "confirm", "user": "u"}}))[0]["備註"]
    res = result(doc(net=1000, tax=80, total=1080))
    assert ids(res)["AMOUNT_MISMATCH"]["params"]["kind"] == "rate"
    assert "稅額不是銷售額的 5%" in sheet(res, export.rows(res, {}))[0]["備註"]
    assert ids(result(doc(total=1500)))["AMOUNT_MISMATCH"]["params"]["kind"] == "sum"


def test_a_two_part_invoice_with_only_its_total_is_complete():
    res = result(doc(doc_type="two_part_register", net=None, tax=None, total=1050))
    r = row(res)
    assert "AMOUNT_MISMATCH" not in ids(res) and (r["status"], r["net"], r["tax"]) == ("READY", 1000, 50)


# ---- two copies of the program on one folder ----

def test_two_programs_on_one_folder_do_not_break_the_record(tmp_path):
    p, key = tmp_path / "op.jsonl", b"k" * 32
    a, b = AuditLog(p, key=key, append=True), AuditLog(p, key=key, append=True)
    for log, who in ((a, "1"), (b, "2"), (a, "3"), (b, "4")):
        log.add("login", user=who)
    d = AuditLog.verify_detail(p, key)
    assert d["n"] == 4 and AuditLog.verify(p, key)[0]
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join([lines[0], lines[1].replace('"2"', '"9"'), *lines[2:]]) + "\n", encoding="utf-8")
    AuditLog(p, key=key, append=True).add("login", user="5")
    assert not AuditLog.verify(p, key)[0]                # an edited line is still found
