"""The .xlsx for the bookkeeper: Chinese, in the page's own words, and the decision a person made really changes the line.
SYNTHETIC."""
import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ledger_room import export, filing_sheet, pipeline
from tests.test_required_fields import DOC, _post, doc, result
from tests.test_web_review import web  # noqa: F401  (fixture)
from tests.test_web_security import req
from tests.test_xlsx_export import cells

STATIC = Path(__file__).resolve().parents[1] / "web" / "static"


@pytest.fixture(autouse=True)
def strict(monkeypatch):
    monkeypatch.setattr(pipeline, "STRICT", True)


def flagged(rule="S19_NONDEDUCTIBLE", severity="warning", **kw):
    res = result(doc(**kw))
    res["exceptions"] = [{"doc_id": DOC, "client_id": res["docs"][0]["client_id"], "rule_id": rule, "severity": severity}]
    return res


def line(res, decision=None, **more):
    rows = export.rows(res, {DOC: {"decision": decision, "user": "amy", "note": "", **more}} if decision else {})
    head, row = filing_sheet.table(res, rows)
    return rows[0], dict(zip(head, row))


@pytest.mark.parametrize("severity", ["warning", "medium"])
def test_file_as_read_claims_the_tax_of_a_voucher_the_rules_had_doubts_about(severity):
    """照這樣報 on a doubtful tax asks what the purchase was for. Told it was for the business or for resale, the file claims the
    tax and says who said so; without that answer the line keeps deduction code 3."""
    res = flagged(severity=severity)
    assert line(res)[0]["deduction_code_扣抵代號"] == "3"                 # nobody has decided: the careful one
    r, x = line(res, "confirm")
    assert (r["status"], r["deduction_code_扣抵代號"]) == ("READY", "3") and "改成可以扣" not in x["備註"]
    r, x = line(res, "confirm", art19=True)
    assert (r["status"], r["deduction_code_扣抵代號"]) == ("READY", "1")
    assert (x["結果（記帳士請再確認）"], x["扣抵代號"], x["決定"]) == ("這期要報", "1", "照這樣報") and "改成可以扣" in x["備註"]
    r, x = line(res, "nondeductible")
    assert r["deduction_code_扣抵代號"] == "3" and x["決定"] == "不能扣稅" and "改成可以扣" not in x["備註"]
    assert "Art. 19 to confirm" not in r["note"]                          # decided, so no longer to confirm


def test_a_settled_voucher_does_not_say_resolve_first():
    res = flagged("READ_REVIEW", "review")
    assert "resolve first: READ_REVIEW" in line(res)[0]["note"] and line(res)[1]["結果（記帳士請再確認）"] == "還沒決定"
    assert "有欄位要對照紙本" in line(res)[1]["備註"]
    for d in export.DECISIONS:
        r, x = line(res, d)
        assert "resolve first" not in r["note"] and "還沒決定" not in x["備註"]
    assert x["結果（記帳士請再確認）"] == "這期不報" and x["決定"] == "留到下期"


def test_every_note_has_chinese_and_none_of_it_is_english():
    assert set(filing_sheet.NOTES_ZH) | {f"d_{d}" for d in export.DECISIONS} == set(export.NOTES)
    kw = {"rules": "READ_REVIEW, ZERO_TAX", "fields": "tax, date", "field": "net", "old": None, "new": 5, "ev": "ocr", "who": "amy", "v": "04595258"}
    text = filing_sheet.note_zh([(k, kw) for k in export.NOTES])
    assert not re.search(r"[A-Za-z]{3,}", text), text
    assert "還缺：稅額、日期" in text and "銷售額照紙本改成 5（程式讀成 空白）" in text


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_reasons_are_the_words_of_the_page():
    code = ('const fs=require("fs"),vm=require("vm"),c=vm.createContext({console});'
            'vm.runInContext(fs.readFileSync(process.argv[1],"utf8")+";globalThis.R=RULES_TEXT;globalThis.T=I18N",c);'
            'process.stdout.write(JSON.stringify({rules:Object.fromEntries(Object.entries(c.R).map(([k,v])=>[k,v.zh.v])),'
            'dec:Object.fromEntries(["confirm","nondeductible","exclude","defer"].map((d)=>[d,c.T.zh["d_"+d]]))}))')
    p = subprocess.run([shutil.which("node"), "-e", code, str(STATIC / "i18n.js")], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert p.returncode == 0, p.stderr
    page = json.loads(p.stdout)
    page["rules"]["S19_NONDEDUCTIBLE"] = "這張的稅可能不能扣"         # in the file it stays a question for the bookkeeper
    assert filing_sheet.RULE == page["rules"] and filing_sheet.DECISION == page["dec"]


def test_the_file_is_named_after_the_company_and_laid_out_to_be_read(web):  # noqa: F811
    port, out, run = web
    (out / "runs" / run / "result.json").write_text(json.dumps(flagged(), ensure_ascii=False), encoding="utf-8")
    assert _post(port, "/api/review", {"run": run, "doc_id": DOC, "decision": "confirm", "art19": True})[0] == 200
    r = json.loads(req(port, "GET", f"/api/export?run={run}&format=both")[1])
    assert re.fullmatch(r"申報檔_\S+_\d{8}-\d{4}\.xlsx", r["xlsx"]["name"])
    data = base64.b64decode(r["xlsx"]["b64"])
    head, row = cells(data)
    x = dict(zip([v for _, v in head], row))
    assert x["賣方統一編號"] == ("text", "04595257") and x["稅額"] == ("number", 50) and x["扣抵代號"] == ("text", "1")
    code, _, h = req(port, "GET", f"/api/export?run={run}&format=xlsx")
    assert code == 200 and "filename*=UTF-8''%E7%94%B3%E5%A0%B1%E6%AA%94_" in h.getheader("Content-Disposition")


def test_a_receipt_without_a_format_code_and_an_empty_voucher_can_be_written():
    for d in (doc(doc_type="receipt", tax=None, buyer_ubn=None), doc(**{**dict.fromkeys(doc()["fields"]), "items": []})):
        res = result(d)
        table = filing_sheet.table(res, export.rows(res, {}))
        assert None not in table[1] and len(table[1]) == len(filing_sheet.COLUMNS)
        assert cells(filing_sheet.xlsx(res, export.rows(res, {})))[1]
