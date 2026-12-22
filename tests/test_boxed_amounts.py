"""Amounts written one digit per box (handwritten triplicate invoices: 百萬 十萬 萬 千 百 十 元).

Every page here is hand-made OCR lines (no model, no photo). OCR returns one line per digit; the reader joins a row into
one number, and a joined number counts only when another number on the page supports it.
"""
import math

import pytest

from ledger_room.ocr import Line
from ledger_room.reader import amount_evidence, cn_words_to_int, postprocess

CN = "零壹貳參肆伍陸柒捌玖"
X_YUAN, BOX = 960, 40           # x of the 元 box, box width


def form(net=1900, tax=95, total=1995, tilt=0.0, qty="2", unit="725", item=1450, words=True, drop=(), change=None, extra=()):
    """OCR lines of a boxed triplicate (the one item shown is not the whole net, so it cannot stand in for it).
    drop: cells OCR missed, e.g. ("total", 1) = the 十 digit of the total row.
    change: {cell: text}. extra: more lines (text, x, y, width) before the tilt."""
    t = math.tan(math.radians(tilt))
    out = []

    def put(key, text, x, y, w=20, h=26):
        if key in drop:
            return
        x, y = x - y * t, y + x * t
        out.append(Line(f"L{len(out) + 1}", (change or {}).get(key, text), (int(x), int(y), int(x + w), int(y + h)), 0.95))

    put("title", "統一發票（三聯式）", 60, 40, 260, 36)
    for head, x, w in (("品名", 230, 80), ("數量", 480, 44), ("單價", 600, 44)):
        put(head, head, x, 290, w)
    put("head", "百萬十萬", X_YUAN - 5.5 * BOX - 28, 300, 72, 22)
    for place, head in enumerate(("元", "+", "百", "千", "萬")):       # OCR reads the printed 十 as +
        put(("head", place), head, X_YUAN - BOX * place, 300, 16, 20)
    put("desc", "影印紙", 100, 335, 110)
    put("qty", qty, 505, 335, 18 * len(qty))
    put("unit", unit, 640, 335, 18 * len(unit))
    for name, label, v, y in (("item", None, item, 335), ("net", "銷售額合計", net, 500),
                              ("tax", "營業稅 應稅 零稅率 免稅", tax, 545), ("total", "總計", total, 590)):
        if label:
            put(("label", name), label, 100, y + 8, 20 * len(label))
        for i, ch in enumerate(str(v)):
            place = len(str(v)) - 1 - i
            put((name, place), ch, X_YUAN - 2 - BOX * place, y)
    put("$", "$", X_YUAN - BOX * len(str(total)), 590)
    if words:
        put("words label", "總計新臺幣", 60, 650, 120)
        for k, (d, unit_) in enumerate(((100000, "拾"), (10000, "萬"), (1000, "仟"), (100, "佰"), (10, "拾"), (1, "元整"))):
            put(("words", k), CN[total // d % 10] + unit_, 210 + 90 * k, 650, 70 if d > 1 else 90)
    for i, (text, x, y, w) in enumerate(extra):
        put(("extra", i), text, x, y, w)
    return out


def read(lines, **model):
    """((net, tax, total), confirmed) for these OCR lines and this model reply."""
    fields, prov, _, _ = postprocess({"type": "triplicate_invoice", **model}, lines)
    return (fields["net"], fields["tax"], fields["total"]), prov["total"] != "unconfirmed"


# ---- a row that was read whole ------------------------------------------------------------------------------------

@pytest.mark.parametrize("net,tax,total", [(1900, 95, 1995), (16460, 823, 17283), (940, 47, 987), (190500, 9525, 200025)])
@pytest.mark.parametrize("tilt", [-3, 0, 3])
def test_every_box_read_gives_the_three_amounts(net, tax, total, tilt):
    assert read(form(net, tax, total, tilt)) == ((net, tax, total), True)
    assert read(form(net, tax, total, tilt, words=False)) == ((net, tax, total), True)      # net + tax = total is enough


def test_the_evidence_box_covers_the_whole_number():
    _, _, boxes, _ = postprocess({"type": "triplicate_invoice"}, form())
    x0, _, x1, _ = boxes["total"]
    assert x0 <= X_YUAN - 2 - 3 * BOX and x1 >= X_YUAN + 18


def test_two_boxes_read_as_one_line():
    lines = form(350, 18, 368, words=False, drop=[("net", 1), ("net", 0), ("total", 2), "$"],
                 change={("net", 2): "35"}, extra=[("$3", X_YUAN - 3 * BOX, 590, 60)])
    lines = [l if l.text != "35" else Line(l.id, l.text, (l.box[0], l.box[1], l.box[0] + 60, l.box[3]), l.conf) for l in lines]
    got, confirmed = read(lines)
    assert got[0] is None and not confirmed                               # '35' has no 元 digit: it is not 35 dollars
    lines.append(Line("L90", "0", (X_YUAN - 2, 500, X_YUAN + 18, 526), 0.9))
    assert read(lines) == ((350, 18, 368), True)


def test_a_dollar_sign_or_the_word_yuan_next_to_the_digits():
    assert read(form(change={"$": "NT$"})) == ((1900, 95, 1995), True)
    assert read(form(extra=[("元整", X_YUAN + BOX, 590, 50)])) == ((1900, 95, 1995), True)


def test_a_form_without_the_box_heads_is_left_as_it_was():
    heads = [("head", p) for p in range(5)]
    ev = amount_evidence(form(drop=heads), "triplicate_invoice")
    assert ev["boxed"] == set() and ev["net_label"] == [1]


def test_a_number_written_across_the_boxes_in_one_go_still_counts():
    whole = [(f"{v:,}", X_YUAN - 60, y, 78) for v, y in ((1900, 500), (95, 545), (1995, 590))]
    cells = [(n, p) for n in ("net", "tax", "total") for p in range(4)]
    assert read(form(drop=[*cells, "$"], extra=whole)) == ((1900, 95, 1995), True)


# ---- counter-examples: never confirmed and wrong ------------------------------------------------------------------

RIGHT = (1900, 95, 1995)
CELLS = [(name, place) for name, v in zip(("net", "tax", "total"), RIGHT) for place in range(len(str(v)))]


def never_confirmed_and_wrong(got, confirmed):
    return not confirmed or (got[2] == RIGHT[2] and all(g in (None, r) for g, r in zip(got, RIGHT)))


@pytest.mark.parametrize("tilt", [-3, 0, 3])
@pytest.mark.parametrize("words", [True, False])
@pytest.mark.parametrize("cell", CELLS)
def test_one_box_missed(cell, words, tilt):
    lines = form(tilt=tilt, words=words, drop=[cell])
    got, confirmed = read(lines)
    assert all(g in (None, r) for g, r in zip(got, RIGHT))                 # blank, never a shorter number
    assert never_confirmed_and_wrong(got, confirmed)
    if cell[0] == "total":
        assert not confirmed
        # the model saw the same digits: its agreeing with the short number is no second source
        short = int("".join(ch for place, ch in zip((3, 2, 1, 0), "1995") if place != cell[1]))
        assert not read(lines, total=short)[1]


@pytest.mark.parametrize("words", [True, False])
@pytest.mark.parametrize("cell", CELLS)
def test_one_digit_misread(cell, words):
    for digit in "0123456789":
        assert never_confirmed_and_wrong(*read(form(words=words, change={cell: digit})))


@pytest.mark.parametrize("y", [500, 545, 590])
@pytest.mark.parametrize("place", range(7))
def test_a_stray_digit_in_the_boxes(place, y):
    assert never_confirmed_and_wrong(*read(form(extra=[("1", X_YUAN - 2 - BOX * place, y, 18)])))


def test_single_digit_quantity_and_unit_price_are_not_amounts():
    lines = form(120, 6, 126, qty="2", unit="5", item=10, words=False)
    assert amount_evidence(lines, "triplicate_invoice")["on_page"] == {10, 120, 6, 126}
    assert read(lines, total=5) == ((120, 6, 126), True)                  # the model took the unit price
    # the unit price is printed whole on the page, but outside the amount boxes
    assert read(form(1900, 95, 1995, qty="1", unit="1,900", drop=[("total", 0)], words=False), total=1900)[1] is False


def test_no_tax_and_a_tax_that_lost_its_digits():
    assert read(form(2000, 0, 2000)) == ((2000, 0, 2000), True)
    got, _ = read(form(4190, 210, 4400, drop=[("tax", 2), ("tax", 1)]))    # only the 0 of 210 was read
    assert got == (4190, None, 4400)


def test_buyer_ubn_boxes_above_the_table_are_not_amounts():
    ubn = [(ch, 700 + 44 * i, 150, 20) for i, ch in enumerate("23158359")]
    lines = form(extra=ubn)
    assert read(lines) == ((1900, 95, 1995), True)
    assert amount_evidence(lines, "triplicate_invoice")["boxed"] == {1450, 1900, 95, 1995}


# ---- the amount in words, printed form: every place is there ---------------------------------------------------------

def test_words_cut_into_pieces_are_read_as_one_row():
    ev = amount_evidence(form(16460, 823, 17283, tilt=3), "triplicate_invoice")
    assert ev["words"] == 17283
    assert amount_evidence(form(drop=[("words", 3)]), "triplicate_invoice")["words"] is None      # 玖佰 missed


def test_words_of_a_form_that_prints_every_place():
    assert cn_words_to_int("零拾零萬壹仟玖佰玖拾伍元整") == 1995
    assert cn_words_to_int("總計新零拾零萬肆仟肆佰零拾零元整") == 4400
    assert cn_words_to_int("零拾伍萬捌仟柒佰壹拾元整") is None              # the 元 digit was not read
    assert cn_words_to_int("零拾零萬壹仟玖拾伍元整") is None                # 佰 was not read
    assert cn_words_to_int("壹仟玖X玖拾伍元整") is None                    # cut in two by a misread character
