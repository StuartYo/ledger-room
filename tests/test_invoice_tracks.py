"""The issued invoice prefixes (字軌) strict reading uses as the second source for the two letters."""
import json
from pathlib import Path

from ledger_room.pipeline import issued_prefixes

PERIODS = json.loads((Path(__file__).resolve().parents[1] / "ledger_room" / "data" / "invoice_tracks.json")
                     .read_text(encoding="utf-8"))["periods"]
LETTERS = [a + b for a in "ABCDEFGHJKLMNPQRSTUVWXYZ" for b in "ABCDEFGHJKLMNPQRSTUVWXYZ"]   # I and O are never issued


def test_2027_prefixes_run_on_from_2026_without_a_gap_or_a_repeat():
    seen = []
    for m in range(1, 13, 2):
        assert PERIODS[f"116{m:02d}"] == PERIODS[f"116{m + 1:02d}"]
        seen += sorted(x for v in PERIODS[f"116{m:02d}"].values() for x in v)
    assert len(seen) == len(set(seen)) == 6 * 51
    assert seen == LETTERS[LETTERS.index("JG"):LETTERS.index("WZ") + 1]
    last_2026 = max(x for v in PERIODS["11512"].values() for x in v)
    assert LETTERS.index("JG") - LETTERS.index(last_2026) == 2     # the MOF list leaves one pair unused between periods


def test_a_january_2027_invoice_has_a_second_source_for_its_letters():
    assert "JG" in issued_prefixes("2027-01-15")
    assert "JG" not in issued_prefixes("2027-03-15")
