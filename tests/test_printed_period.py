"""The period header of an e-invoice (115年09-10月): what OCR read on the page decides, not the model. Hand-made OCR lines."""
import pytest

from ledger_room.ocr import Line
from ledger_room.reader import postprocess

ECHO = "e-invoice period header such as 115年09-10月, else null"          # what a small model copies from the prompt


def e_invoice(header="115年07-08月"):
    rows = ["電子發票證明聯", header, "JE-36157694", "2026-10-12 12:14:01", "隨機碼:0829"]
    return [Line(f"L{i}", s, (50, 40 * i, 300, 40 * i + 26), 0.95) for i, s in enumerate(rows) if s]


@pytest.mark.parametrize("said,printed,want", [
    (ECHO, "115年07-08月", "2026-07/2026-08"),
    ("115年09-10月", "115年07-08月", "2026-07/2026-08"),
    (None, "115年07-08月", "2026-07/2026-08"),
    ("115年07-08月", None, "2026-07/2026-08"),        # OCR read no header: the model's reading is kept
    (ECHO, None, None),                              # the prompt's example is not a reading
    (None, "5115年09-10月", None),                   # a stray digit in front of the year: not a year, so not a period
])
def test_the_printed_period_wins(said, printed, want):
    fields, prov, _, _ = postprocess({"type": "e_invoice", "period": said}, e_invoice(printed))
    assert fields["invoice_period"] == want
    assert prov.get("invoice_period") == ("unconfirmed" if said == "115年09-10月" else None)


