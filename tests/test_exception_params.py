"""The figures the page puts in its own sentences come with the exception ("params"); the English message is unchanged."""
from datetime import date

from ledger_room.rules import Doc, Item, run_rules

CLIENT = {"id": "C01", "name": "甲商行", "ubn": "04595257", "period": ["2026-09-01", "2026-10-31"],
          "policy": {"lodging": 3600, "any": 20000}}
OTHER = {**CLIENT, "id": "C02", "name": "乙商行", "ubn": "12345675"}


def doc(n=1, client="C01", **kw):
    kw = {"month": "2026-09", "doc_type": "receipt", "date": date(2026, 9, 10), "seller_name": "丙行",
          "seller_ubn": "22099131", "net": None, "tax": None, "total": 1050, "items": [Item("名片", 1, 1050)], **kw}
    return Doc(f"{client}/2026-09/{n}.jpg", client, **kw)


def found(rule_id, *docs):
    return [e.to_dict() for e in run_rules(list(docs), {"C01": CLIENT, "C02": OTHER}) if e.rule_id == rule_id]


def test_limit_carries_the_limit_and_the_kind_of_expense():
    e, = found("OVER_LIMIT", doc(total=4500, items=[Item("住宿標準雙人房1晚", 1, 4500)]))
    assert e["params"] == {"category": "lodging", "limit": 3600}
    assert e["message"] == "lodging total NT$4,500 exceeds the client limit NT$3,600 per document (matched '住宿')."
    e, = found("OVER_LIMIT", doc(total=25000))
    assert e["params"] == {"category": None, "limit": 20000}


def test_nondeductible_carries_the_word_that_triggered_it():
    e, = found("S19_NONDEDUCTIBLE", doc(doc_type="e_invoice", invoice_no="AB12345678", buyer_ubn=CLIENT["ubn"],
                                         net=1000, tax=50, items=[Item("員工旅遊團費", 1, 1000)]))
    assert e["params"] == {"category": "employee_benefit", "keyword": "員工旅遊"}


def test_period_says_which_of_the_three_cases_it_is():
    kinds = [found("PERIOD_MISMATCH", doc(date=d, invoice_period=p))[0]["params"] for d, p in (
        (date(2026, 8, 30), None), (date(2026, 11, 2), None), (date(2026, 9, 5), "2026-07/2026-08"))]
    assert kinds == [{"kind": "early"}, {"kind": "late"}, {"kind": "label"}]


def test_duplicate_says_what_the_two_copies_share():
    same_no = found("DUP_CROSS_CLIENT", doc(invoice_no="AB12345678"), doc(client="C02", invoice_no="AB12345678"))
    assert [e["params"] for e in same_no] == [{"match": "number"}] * 2
    same_sale = found("DUP_CROSS_CLIENT", doc(), doc(client="C02"))
    assert [e["params"] for e in same_sale] == [{"match": "sale"}] * 2
    slip = found("DUP_CROSS_MONTH", doc(1), doc(2, doc_kind="payment_slip"))
    assert [e["params"] for e in slip] == [{"match": "slip"}]


def test_an_exception_without_figures_has_no_params_key():
    e, = found("UBN_CHECKSUM", doc(seller_ubn="04595258"))
    assert "params" not in e


def test_amounts_say_which_of_the_two_checks_failed():
    def kind(**f):
        return found("AMOUNT_MISMATCH", doc(doc_type="e_invoice", invoice_no="AB12345678", buyer_ubn=CLIENT["ubn"], **f))[0]["params"]
    assert kind(net=3040, tax=1390, total=4430) == {"kind": "rate"} and kind(net=3040, tax=152, total=4430) == {"kind": "sum"}
