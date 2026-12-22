"""One photo with two or more invoices on it is stopped: only one of them would be filed, or a mix of both. A statement or
an allowance slip prints other invoices' numbers by design and is not stopped for that. All SYNTHETIC."""
import json

import pytest

from ledger_room import export, pipeline, rules
from tests.test_zero_tax import CL, CONFIRM, DOC, E_INVOICE, REPLY, TRIPLICATE, read

AMOUNTS = ["銷售額合計 12,000", "營業稅 600", "總計 12,600"]
OK = dict(net=12000, tax=600, total=12600)


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def found(res):
    return {e["rule_id"] for e in res["exceptions"]}


def test_one_invoice_is_filed_as_before():
    res = read(TRIPLICATE + AMOUNTS, **OK)
    assert found(res) == set() and export.rows(res)[0]["status"] == "READY"


@pytest.mark.parametrize("second", ["CD-87654321", "CD87654321", "發票號碼：CD 87654321", "cd-87654321"])
def test_a_second_invoice_number_on_the_photo_stops_it(second):
    res = read(TRIPLICATE + AMOUNTS + ["三聯式統一發票", second, "總計 2,100"], **OK)
    assert found(res) == {"SEVERAL_INVOICES"}
    r = export.rows(res)[0]
    assert r["status"] == "HOLD" and "SEVERAL_INVOICES" in r["note"]
    # a person who looked and sees one invoice can still file it
    assert export.rows(res, CONFIRM)[0]["status"] == "READY"
    assert export.rows(res, {DOC["doc_id"]: {"decision": "exclude", "user": "u"}})[0]["status"] == "NOT_IN_FILE"


def test_the_same_number_printed_twice_is_one_invoice():
    res = read(TRIPLICATE + AMOUNTS + ["AB12345678", "ab-12345678"], **OK)
    assert found(res) == set()


def test_two_invoices_are_stopped_even_when_the_one_read_would_be_left_out():
    """The reader picked the invoice without this client's UBN; the other one on the photo may be deductible."""
    res = read(["電子發票證明聯", "AB-12345678", "2026-09-14 10:20:30", "隨機碼 1234 總計 105", "賣方 04595257",
                "電子發票證明聯", "CD-87654321", "2026-09-15 11:20:30", "總計 2100", "賣方 04595257 買方 30814973"],
               type="e_invoice", buyer_ubn=None, net=None, tax=None, total=105)
    assert "SEVERAL_INVOICES" in found(res) and export.rows(res)[0]["status"] == "HOLD"


@pytest.mark.parametrize("title", ["營業人銷貨退回進貨退出或折讓證明單", "銷貨退回或折让证明单"])
def test_an_allowance_slip_lists_other_invoices_and_is_not_stopped_for_that(title):
    res = read([title, "發票 AB-12345678", "發票 CD-87654321", "買受人統一編號 30814973", "賣方統一編號 04595257",
                "115年9月14日"] + AMOUNTS, **OK)
    assert "SEVERAL_INVOICES" not in found(res)


@pytest.mark.parametrize("title,kind", [("交易明細", "transaction_detail"), ("信用卡簽單", "payment_slip")])
def test_a_statement_stays_a_statement(title, kind):
    text = " ".join([title, "AB-12345678 1,050", "CD-87654321 2,100"])
    assert rules.voucher_kind(text, None) == kind
    d = pipeline.to_rule_doc(DOC, {"doc_type": "receipt", "date": "2026-09-14", "total": 3150}, {},
                             [{"id": "L1", "text": text, "box": [0, 0, 1, 1], "conf": 1}])
    assert "SEVERAL_INVOICES" not in {e.rule_id for e in rules.run_rules([d], CL)}


def test_a_utility_bill_with_earlier_invoice_numbers_is_not_stopped():
    text = "台灣電力公司 繳費通知 電號 07-12-3456-78-9 已開立發票 AB-12345678 CD-87654321 應繳總金額 2,100"
    d = pipeline.to_rule_doc(DOC, {"doc_type": "receipt", "date": "2026-09-14", "total": 2100}, {},
                             [{"id": "L1", "text": text, "box": [0, 0, 1, 1], "conf": 1}])
    assert [e.rule_id for e in rules.run_rules([d], CL)] == ["UTILITY_BILL_PLATFORM"]


def test_other_numbers_are_not_invoice_numbers():
    # a phone number, an order number with more letters, a member id with a label, a longer number
    text = ("統一發票 AB-12345678 TEL 02 23456789 FAX 23456780 訂單 ABC12345679 卡號 XY123456789012 No 12345670 "
            "NO.12345671 ID 87654321")
    assert rules.voucher_kind(text, "AB12345678") is None
