"""The export as .xlsx: tax IDs, invoice numbers and codes are text, so a leading 0 survives Excel; amounts are numbers.
Read back here with the standard library (and with openpyxl in test_voucher_export.py, where it is installed). SYNTHETIC."""
import base64
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile

import pytest

from ledger_room import export, pipeline
from ledger_room import voucher_export as ve
from tests.test_required_fields import DOC, _post, doc, result
from tests.test_web_review import web  # noqa: F401  (fixture)
from tests.test_web_security import req

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def cells(data: bytes) -> list[list[tuple]]:
    """[[(kind, value)]] per row: kind "text" (with the @ format), "number" or "formula"."""
    z = zipfile.ZipFile(io.BytesIO(data))
    assert z.testzip() is None
    for n in z.namelist():
        ET.fromstring(z.read(n))                       # every part is well-formed XML
    fmt = [x.get("numFmtId") for x in ET.fromstring(z.read("xl/styles.xml")).find(f"{NS}cellXfs")]
    out = []
    for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(f"{NS}row"):
        row = []
        for c in r:
            assert re.fullmatch(r"[A-Z]+\d+", c.get("r"))
            if c.find(f"{NS}f") is not None:
                row.append(("formula", c.find(f"{NS}f").text))
            elif c.get("t") == "inlineStr":
                assert fmt[int(c.get("s"))] == "49"     # @: stays text when edited in Excel
                row.append(("text", c.find(f"{NS}is/{NS}t").text or ""))
            else:
                row.append(("number", int(c.find(f"{NS}v").text)))
        out.append(row)
    return out


def test_the_voucher_list_is_written_without_any_extra_package(tmp_path):
    res = result(doc(seller_name="=1+1", items=[{"desc": "a\x07<b>&\"c\""}]))
    p = ve.write(res, tmp_path / "v.csv")
    assert p.suffix == ".xlsx"
    head, row = cells(p.read_bytes())
    r = dict(zip([v for _, v in head], row))
    assert list(r) == ve.COLUMNS
    assert r["賣方統編"] == ("text", "04595257") and r["發票號碼"] == ("text", "AB12345678")
    assert (r["格式代號"], r["扣抵代號"], r["課稅別"]) == (("text", "21"), ("text", "1"), ("text", "1"))
    assert (r["未稅金額"], r["稅額"], r["總額"]) == (("number", 1000), ("number", 50), ("number", 1050))
    assert r["賣方名稱"] == ("text", "=1+1") and r["摘要"] == ("text", 'a<b>&"c"')


def test_web_export_as_xlsx_has_the_same_lines_as_the_csv(web):  # noqa: F811
    port, out, run = web
    rdir = out / "runs" / run
    (rdir / "result.json").write_text(json.dumps(result(doc(net=None)), ensure_ascii=False), encoding="utf-8")
    assert _post(port, "/api/correct", {"run": run, "doc_id": DOC, "field": "net", "value": "1000"})[0] == 200
    code, text, _ = req(port, "GET", f"/api/export?run={run}")
    rows = list(csv.reader(io.StringIO(text.decode("utf-8-sig"))))
    code, data, headers = req(port, "GET", f"/api/export?run={run}&format=xlsx&lang=en")
    assert code == 200 and "spreadsheetml" in headers.getheader("Content-Type")
    assert f"ledger_room_{run}_media_reviewed_masked.xlsx" in headers.getheader("Content-Disposition")
    got = cells(data)
    assert [[str(v) for _, v in r] for r in got] == rows
    r = dict(zip(rows[0], got[1]))
    assert r["seller_ubn"] == ("text", "04595257") and r["date_roc"] == ("text", "1150914")
    assert r["format_code_格式代號"] == ("text", "21") and r["tax"] == ("number", 50)
    # both downloads are on record and remembered for the next period
    log = [json.loads(x) for x in (rdir / "review.jsonl").read_text(encoding="utf-8").splitlines()]
    ex = [e for e in log if e["event"] == "export"]
    assert len(ex) == 2 and ex[0]["filed"] == ex[1]["filed"] and export.rows(result(doc()))[0]["status"] == "READY"


def test_the_page_gets_both_files_from_one_export(web):  # noqa: F811
    """The result screen shows the lines (the CSV) and saves the .xlsx: one press on Export is one entry on record."""
    port, out, run = web
    rdir = out / "runs" / run
    (rdir / "result.json").write_text(json.dumps(result(doc()), ensure_ascii=False), encoding="utf-8")
    code, data, _ = req(port, "GET", f"/api/export?run={run}&format=both&lang=en")
    r = json.loads(data)
    assert code == 200 and [f["name"] for f in (r["xlsx"], r["csv"])] == [f"ledger_room_{run}_media_reviewed_masked.{x}" for x in ("xlsx", "csv")]
    log = [json.loads(x) for x in (rdir / "review.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len([e for e in log if e["event"] == "export"]) == 1
    rows = list(csv.reader(io.StringIO(r["csv"]["csv"].lstrip("\ufeff"))))
    assert [[str(v) for _, v in x] for x in cells(base64.b64decode(r["xlsx"]["b64"]))] == rows
    assert req(port, "GET", f"/api/export?run={run}")[1].decode("utf-8-sig") == r["csv"]["csv"].lstrip("\ufeff")
