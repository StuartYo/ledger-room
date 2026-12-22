import re

from ledger_room import rules, ubn


def test_stdnum_examples():
    # python-stdnum doctest examples
    assert ubn.is_valid_new("00501503")
    assert not ubn.is_valid_new("00501502")
    # 7th digit is 7: S=39, S+1=40
    assert ubn.weighted_sum("12345675") == 39
    assert ubn.is_valid_new("12345675")
    assert ubn.is_valid_old("12345675")
    assert not ubn.is_valid_new("12345678")


def test_new_rule_is_superset_of_old():
    import random

    rnd = random.Random(0)
    for _ in range(5000):
        n = f"{rnd.randrange(10**8):08d}"
        if ubn.is_valid_old(n):
            assert ubn.is_valid_new(n), n


def test_new_only_numbers_exist():
    # a number with S % 10 == 5 passes new rule but fails old rule
    found = [f"{i:08d}" for i in range(10**6, 10**6 + 2000)
             if ubn.is_valid_new(f"{i:08d}") and not ubn.is_valid_old(f"{i:08d}")]
    assert found
    c = ubn.check(found[0])
    assert c.valid_new and not c.valid_old
    assert "legacy" in c.explanation


def test_malformed():
    c = ubn.check("1234567")
    assert not c.well_formed and not c.valid_new
    c = ubn.check("1234567A")
    assert not c.well_formed
    c = ubn.check(None)
    assert not c.well_formed


def test_make_valid():
    for n in ubn.make_valid("5201314"):
        assert ubn.is_valid_new(n)
    assert len(ubn.make_valid("5201314")) >= 1


def seller_review(number):
    d = rules.Doc("a", "A", "2026-09", doc_type="e_invoice", invoice_no="VK54356052", seller_ubn=number,
                  buyer_ubn="00501503", net=1562, tax=78, total=1640, uncertain={"seller_ubn": "ocr-role"})
    ex = rules.run_rules([d], {"A": {"id": "A", "name": "甲", "ubn": "00501503", "policy": {},
                                     "period": ["2026-09-01", "2026-10-31"]}})
    return [e for e in ex if "seller_ubn" in e.evidence_fields]


def test_review_of_an_unconfirmed_ubn_says_when_the_check_digit_is_wrong_too():
    bad, good = seller_review("82731425"), seller_review("12345675")
    assert [(e.rule_id, e.severity) for e in bad] == [(e.rule_id, e.severity) for e in good] == [("READ_REVIEW", "review")]
    assert re.search(r"check digit is wrong too.*misread.*printed wrong", bad[0].message)
    assert "check digit" not in good[0].message
