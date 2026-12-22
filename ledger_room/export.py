"""Per-run CSV export laid out like the input (進項) records of the VAT media filing file (進項媒體申報檔).

Each document gets the 格式代號 (voucher format code) and 扣抵代號 (deduction code) a bookkeeper would key in, plus a
status that says whether the line can go into this period's filing:

  READY       shown as "pre-checked (a bookkeeper still signs off every line)": no blocking exception; deduction
              code 1, or 3 when Art. 19 makes the input tax non-deductible. Not a sign-off: the 記帳士 still checks
              every line before filing.
  HOLD        a blocking exception (bad UBN, duplicate, already claimed in another period, date after the period,
              header/date conflict, unconfirmed read, net + tax not equal to the total, a tax of 0, several invoices on
              one photo, buyer UBN unreadable or not certain, an air or ship ticket whose route nobody has checked, a
              receipt that prints a tax amount but is not a voucher kind Ledger Room recognises, a customs certificate to
              key by hand), or a decision to file it while something the filing needs is still missing (missing_fields)
  NOT_IN_FILE  no input tax for this client (a taxi receipt, a consumer e-invoice without buyer UBN, another company's
              UBN): an expense voucher, not a VAT input line; or the invoice is already in the e-invoice platform
              download (IN_PLATFORM), which is imported on its own; or a utility bill (UTILITY_BILL_PLATFORM): its
              e-invoice is in the platform download, and the number printed on the bill is an earlier period's
              e-invoice. Also the lines of the platform download itself that need a look (platform_rows): what a
              reviewer decided on them is changed in the download, never entered from this file

Codes used (the bookkeeper must confirm them against the firm's own accounting software before relying on them):
  格式代號 21  三聯式、電子計算機統一發票 (input)
  格式代號 22  二聯式收銀機統一發票、載有稅額之其他憑證 (input): here a two-part register invoice with the buyer's UBN,
              or an employee's business-travel ticket (train, bus, high-speed rail, ship, aircraft; Enforcement Rules
              Art. 38(1)(10)). Any other receipt that prints a tax amount is HOLD: only voucher kinds the MOF approved
              (Art. 38(1)(13)) count, and Ledger Room cannot tell which those are from a photo.
  格式代號 25  三聯式收銀機統一發票、一般稅額計算之電子發票 (input)
  格式代號 28  海關代徵營業稅繳納證 (input): detected, always HOLD (key the certificate number and tax by hand)
  扣抵代號 1 / 2   deductible purchases and expenses / deductible fixed assets
  扣抵代號 3 / 4   non-deductible purchases and expenses / non-deductible fixed assets
Fixed assets (2 / 4) are not set automatically: the column fixed_asset_hint says why a line may be one (net of at
least NT$80,000, Audit Regulations Art. 77-1, or an equipment word in the items), and the 記帳士 changes 1 to 2 or 3 to 4.
period_summary() / export_summary.csv: per client and period, the small-business plain receipts (免用統一發票) total,
which the 401 return's input total (進項總金額) must include.
This is a CSV for review and import mapping, not the fixed-width media file itself.
"""
from __future__ import annotations

import csv
import re as _re
from pathlib import Path

from . import rules, ubn

FORMAT_CODE = {"triplicate_invoice": "21", "e_invoice": "25", "two_part_register": "22"}
BLOCKING = {"UBN_CHECKSUM", "DUP_CROSS_MONTH", "DUP_CROSS_CLIENT", "READ_REVIEW", "AMOUNT_MISMATCH", "BUYER_PRESUMED",
            "RECEIPT_TAX_UNVERIFIED", "CUSTOMS_KEY_BY_HAND", "VOID_ON_PLATFORM", "ZERO_TAX",
            "SEVERAL_INVOICES",
            # period check (period_check.py): in result["period_check"]["exceptions"], not in the run's own
            "DUP_PRIOR_FILING", "PLATFORM_AMOUNT_DIFF", "PLATFORM_RECORD_CONFLICT"}


def is_blocking(e: dict) -> bool:
    """Whether an exception keeps its voucher out of the file until a person has decided."""
    return e["rule_id"] in BLOCKING or (e["rule_id"] in ("PERIOD_MISMATCH", "TRANSPORT_TICKET") and e["severity"] != "warning")


STATUS_LABEL = {
    "READY": "pre-checked (a bookkeeper still signs off every line)",
    "HOLD": "on hold: resolve the exceptions first",
    "NOT_IN_FILE": "not an input line for this client's filing",
}
COLUMNS = ["client_id", "client_ubn", "doc_id", "status", "status_label", "format_code_格式代號",
           "deduction_code_扣抵代號", "tax_type_課稅別", "invoice_no", "date", "date_roc", "seller_ubn", "buyer_ubn",
           "net", "tax", "total", "fixed_asset_hint", "exceptions", "note"]
# What a line's note can say. The .xlsx for the bookkeeper says the same in Chinese (filing_sheet.NOTES_ZH).
NOTES = {
    "unread": "not read: check the paper and key it in by hand",
    "utility": "utility bill: input tax comes from the platform e-invoice; keep the bill as payment proof",
    "platform": "already in the platform download: not entered again",
    "platform_art19": "Art. 19 may apply: check the deduction code of this invoice in the platform download",
    "type": "voucher type not recognised: choose it from the paper",
    "expense": "no input tax for this client: expense voucher only",
    "presumed": "buyer UBN not readable: check the paper",
    "buyer_unsure": "buyer UBN read as {v}, which is not this client, but not for certain: check the paper",
    "no_buyer": "no buyer UBN: expense voucher only",
    "other_buyer": "buyer UBN is not this client",
    "ticket_no": "ticket number not read: key it in (the media file needs a voucher number)",
    "resolve": "resolve first: {rules}",
    "zero_tax": "tax is 0: key the 課稅別 (2 zero-rated or 3 exempt) by hand, or correct the tax",
    "from_total": "no tax line printed: net and tax worked out from the total",
    "other_tax": ("receipt shows a tax amount: confirm it is a voucher kind the MOF allows as 載有稅額之其他憑證 before "
                  "claiming input tax (VAT Enforcement Rules Art. 38(1)(13), " + rules.ART38_URL + ")"),
    "ticket": "transport ticket, input tax = total x 5 / 105: confirm this was an employee's business trip",
    "ticket_far": "air or ship ticket: a domestic fare has input tax, one to an outlying island too; an international fare (zero-rated, VAT Act "
                  "Art. 7(5)) and one that departs from an outlying island (exempt) have none",
    "customs": "customs certificate (format 28): key the 14-character 繳納證號碼 and the tax by hand",
    "art19": "Art. 19 to confirm: code 3 unless bought for resale or as a business cost",
    "art19_claimed": "Art. 19: the reviewer confirmed what it was for, so the tax is claimed",
    "prior": "prior-period voucher: deferred claim (Enforcement Rules Art. 29)",
    "several": "resolve first: SEVERAL_INVOICES",
    "ubn_bad": "{field} {v} fails the check-digit rule: misread, or printed wrong on the paper",
    "tax_rate": "net + tax = total, but the tax is not 5% of the net",
    "asset": "may be a fixed asset: confirm deduction code 2 (or 4 if non-deductible)",
    "agent": "{field} agent-verified ({ev}): read {old}, agent {new}",
    "corrected": "{field} corrected by {who}: read {old}, paper {new}",
    "missing": "still missing: {fields}",
    "d_confirm": "reviewer checked the paper: confirmed",
    "d_nondeductible": "reviewer: input tax not deductible (code 3)",
    "d_exclude": "reviewer: left out of this filing",
    "d_defer": "reviewer: deferred to a later period (Enforcement Rules Art. 29)",
    # a line of the platform download (platform_rows): what to do with it there
    "p_line": "line of the e-invoice platform download, not entered from this file",
    "p_confirm": "keep it in the download as it is",
    "p_nondeductible": "set its deduction code to 3 in the download",
    "p_exclude": "take it out of the download",
    "p_defer": "take it out of the download this period and claim it later",
}
# settled once a person has decided on the voucher
SETTLED = {"resolve", "several", "art19"}


def note_en(notes: list[tuple[str, dict]]) -> str:
    return "; ".join(NOTES[k].format(**kw) for k, kw in notes)


def _roc(d: str | None) -> str:
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{int(y) - 1911:03d}{m}{dd}"


def doc_voucher_kind(d: dict) -> str | None:
    """transport_ticket / customs_payment: from the pipeline (OCR text + fields), or from the fields alone for an older
    result.json that does not carry it."""
    if "tax_voucher_kind" in d:
        return d["tax_voucher_kind"]
    f = d["fields"]
    return rules.other_voucher_kind(rules.fields_text(f), f.get("doc_type"))


# What each voucher kind needs before its line can be filed (media_record). A two-part invoice and a ticket go in with the
# tax-inclusive total; a customs certificate has no seller.
UNIFORM_NEEDS = ("invoice_no", "date", "seller_ubn", "buyer_ubn", "net", "tax")
NEEDS = {"two_part_register": ("invoice_no", "date", "seller_ubn", "buyer_ubn", "total"),
         "transport_ticket": ("invoice_no", "date", "seller_ubn", "total"),
         "customs_payment": ("invoice_no", "date", "net", "tax")}


def voucher_no(f: dict, kind: str | None) -> str:
    v = (f.get("customs_cert_no") if kind == "customs_payment" else None) or f.get("invoice_no") or ""
    return v.upper().replace(" ", "")


def _inclusive(d: dict) -> bool:
    """An e-invoice that prints only its total: no net and no tax line, as the reader found or a person says."""
    f = d["fields"]
    return (f.get("doc_type") == "e_invoice" and f.get("net") is None and f.get("tax") is None and bool(f.get("total"))
            and (d.get("provenance") or {}).get("tax") in ("not-printed", "person"))


def _total_only(d: dict) -> bool:
    """The paper prints the tax-inclusive total and nothing else: a two-part invoice always does, some e-invoices do."""
    f = d["fields"]
    return _inclusive(d) or (f.get("doc_type") == "two_part_register" and f.get("net") is None and f.get("tax") is None
                             and bool(f.get("total")))


def _missing(d: dict, kind: str | None) -> list[str]:
    """Fields this document still needs before it can be filed. "tax_type": the tax is 0 and nothing says which 課稅別."""
    f = d["fields"]
    dt = kind or f.get("doc_type")
    out = [] if dt else ["doc_type"]
    needs = NEEDS.get(dt, UNIFORM_NEEDS)
    if d.get("read_failed"):            # typed in by a person: the total is what net + tax is checked against
        if dt == "receipt" and not (f.get("tax") and f.get("buyer_ubn")):
            needs = ("date", "total")   # an expense voucher: no input tax to file
        elif dt != "customs_payment" and "total" not in needs:
            needs += ("total",)
    no = voucher_no(f, kind)
    for k in needs:
        if k == "invoice_no":
            ok = (_CUSTOMS_NO.match(no) if kind == "customs_payment" else
                  _UNIFORM_NO.match(no) or (dt in ("transport_ticket", "receipt") and _OTHER_NO.match(no)))
        elif k in ("net", "tax"):
            ok = f.get(k) is not None or _inclusive(d)
        else:
            ok = f.get(k) not in (None, "")
        if not ok:
            out.append(k)
    return out + (["tax_type"] if _zero_tax(f, kind) else [])


def still_unread(d: dict) -> bool:
    """A photo that could not be read and that nobody has typed in completely yet."""
    return bool(d.get("read_failed")) and bool(_missing(d, doc_voucher_kind(d)))


def _zero_tax(f: dict, kind: str | None) -> bool:
    return f.get("tax") == 0 and (kind == "customs_payment" or (kind is None and f.get("doc_type") in FORMAT_CODE))


REVIEW_COLUMNS = ["review_decision", "reviewed_by", "review_note"]
# A reviewer's decision on one document (web app, review.jsonl), applied on top of what the rules decided:
#   confirm        the paper was checked and this is the client's to file: a HOLD line becomes READY. A line Art. 19 had put
#                  on code 3 (or 4) goes to code 1 (or 2) only with "art19": the reviewer was asked, and says it was for the
#                  business or for resale
#   nondeductible  goes into the file with deduction code 3 (VAT Act Art. 19)
#   exclude        left out of this filing (a duplicate, a voided invoice, not this client's)
#   defer          left out of this period; claimed in a later one (Enforcement Rules Art. 29)
DECISIONS = ("confirm", "nondeductible", "exclude", "defer")


def apply_review(r: dict, dec: dict | None, missing: list[str] | None = None) -> dict:
    """One rows() line with a reviewer's decision ({"decision", "user", "note"}) applied. A line that still misses
    a field the filing needs stays on hold whatever the reviewer confirmed."""
    if not dec or dec.get("decision") not in DECISIONS:
        return r
    k = dec["decision"]
    r = dict(r)
    settled = SETTLED | {"platform_art19"} if r.get("platform") else SETTLED
    notes = [("d_" + k, {})] + [n for n in r.get("notes") or [] if n[0] not in settled]
    if r.get("platform"):               # changed in the platform download, so it never becomes a line to enter
        r["status"] = "NOT_IN_FILE"
        r["deduction_code_扣抵代號"] = "3" if k == "nondeductible" else ""
        notes.append(("p_" + k, {}))
        if k == "confirm" and dec.get("art19"):
            notes.append(("art19_claimed", {}))
    elif missing and k in ("confirm", "nondeductible"):
        r["status"] = "HOLD"
        notes = [("missing", {"fields": ", ".join(missing)})] + (r.get("notes") or [])
    elif k == "confirm":
        if r["status"] == "HOLD":
            r["status"] = "READY" if r["format_code_格式代號"] else "NOT_IN_FILE"
        if r["deduction_code_扣抵代號"] in ("3", "4"):
            if dec.get("art19"):
                r["deduction_code_扣抵代號"] = {"3": "1", "4": "2"}[r["deduction_code_扣抵代號"]]
            notes.append(("art19_claimed" if dec.get("art19") else "art19", {}))
    elif k == "nondeductible":
        if r["format_code_格式代號"]:
            r["status"], r["deduction_code_扣抵代號"] = "READY", "4" if r["deduction_code_扣抵代號"] in ("2", "4") else "3"
        else:
            r["status"] = "NOT_IN_FILE"
    else:
        r["status"] = "NOT_IN_FILE"
    r["status_label"] = STATUS_LABEL[r["status"]]
    r["notes"], r["note"] = notes, note_en(notes)
    r.update(review_decision=k, reviewed_by=dec.get("user") or "", review_note=dec.get("note") or "")
    return r


def rows(result: dict, review: dict[str, dict] | None = None) -> list[dict]:
    """review: {doc_id: decision} from the web app's review log; None = the rules' own statuses only."""
    if review is None:
        return [r for r, _ in _lines(result)]
    out = []
    for r, missing in _lines(result):
        dec = review.get(r["doc_id"])
        out.append(apply_review(r, dec, missing) if dec else {**r, **dict.fromkeys(REVIEW_COLUMNS, "")})
    return out


def platform_rows(result: dict, review: dict[str, dict] | None = None) -> list[dict]:
    """The lines of the e-invoice platform download that period_check has something to say about, laid out like rows(). They
    are imported from the download, so none of them is READY here: the note says what to change there."""
    clients = {c["id"]: c for c in result["clients"]}
    by: dict[str, list[dict]] = {}
    for e in (result.get("period_check") or {}).get("exceptions", []):
        if e.get("source") == "e-invoice" and e["client_id"] in clients:
            by.setdefault(e["doc_id"], []).append(e)
    out = []
    for doc_id, exs in by.items():
        v, ids = exs[0].get("line") or {}, sorted({e["rule_id"] for e in exs})
        held = sorted({e["rule_id"] for e in exs if is_blocking(e)})
        notes: list[tuple[str, dict]] = [("p_line", {})]
        if held:
            notes.append(("resolve", {"rules": ", ".join(held)}))
        if "S19_NONDEDUCTIBLE" in ids:
            notes.append(("platform_art19", {}))
        if "FIXED_ASSET_HINT" in ids:
            notes.append(("asset", {}))
        r = {**dict.fromkeys(COLUMNS, ""), "client_id": exs[0]["client_id"], "client_ubn": clients[exs[0]["client_id"]]["ubn"],
             "doc_id": doc_id, "status": "HOLD" if held else "NOT_IN_FILE", "invoice_no": v.get("invoice_no") or doc_id.split("/")[-1],
             "format_code_格式代號": v.get("format_code") or "", "exceptions": " ".join(ids), "note": note_en(notes), "notes": notes,
             "platform": True, **{k: v[k] for k in ("seller_ubn", "buyer_ubn", "net", "tax", "total") if v.get(k) is not None}}
        r["status_label"] = STATUS_LABEL[r["status"]]
        dec = (review or {}).get(doc_id)
        out.append(apply_review(r, dec) if dec else {**r, **dict.fromkeys(REVIEW_COLUMNS, "")})
    return out


def reviewed_rows(result: dict, review: dict[str, dict]) -> list[dict]:
    """Every line of the file a person exports: the photographed vouchers, then the platform lines with something to decide."""
    return rows(result, review) + platform_rows(result, review)


def missing_fields(result: dict) -> dict[str, list[str]]:
    """{doc_id: what is still needed} for the lines that would be filed; a line without an entry can be confirmed. Besides
    fields: "tax_type" (the tax is 0), "period" (dated after this period, or over ten years before it: Enforcement Rules
    Art. 29), "void" (the platform says the invoice was voided) and "buyer" (the buyer read is another company). No decision
    can file those as they are."""
    return {r["doc_id"]: missing for r, missing in _lines(result) if missing}


def problems(result: dict, doc_id: str) -> list[str]:
    """The reasons that hold this voucher, each with the vouchers it names. A decision to file it was made against these: one
    that appears later (a number corrected on another voucher makes the two the same, or a possible duplicate a certain one)
    has to be decided again."""
    return sorted({"|".join([e["rule_id"], (e.get("params") or {}).get("match") or "", *sorted(e.get("related_docs") or [])])
                   for e in result["exceptions"] + (result.get("period_check") or {}).get("exceptions", [])
                   if e["doc_id"] == doc_id and is_blocking(e)})


def _lines(result: dict) -> list[tuple[dict, list[str]]]:
    """Each document's export line and the fields it still needs before it can be filed."""
    clients = {c["id"]: c for c in result["clients"]}
    ex_by_doc: dict[str, list[dict]] = {}
    period = (result.get("period_check") or {}).get("exceptions", [])
    for e in result["exceptions"] + [e for e in period if e.get("source") == "paper" and e["rule_id"] in BLOCKING]:
        ex_by_doc.setdefault(e["doc_id"], []).append(e)
    out = []
    for d in result["docs"]:
        f, c = d["fields"], clients[d["client_id"]]
        exs = ex_by_doc.get(d["doc_id"], [])
        ids = sorted({e["rule_id"] for e in exs})
        total = f.get("total")
        buyer = f.get("buyer_ubn")
        kind = doc_voucher_kind(d)
        missing = _missing(d, kind)
        zero_tax = _zero_tax(f, kind)
        net = f.get("net")
        other_tax = False
        if kind == "transport_ticket":
            code, tax = "22", rules.transport_input_tax(total)        # Art. 38(4): total x 5 / 105
        elif kind == "customs_payment":
            code, tax = "28", f.get("tax") or 0
        else:
            # not printed (None): inside the total; a tax of 0 stays 0
            tax = f.get("tax")
            if tax is None:
                tax = total - round(total / 1.05) if total and f.get("doc_type") in FORMAT_CODE else 0
                if _total_only(d):
                    net = total - tax
            code = FORMAT_CODE.get(f.get("doc_type") or "")
            if code is None and tax > 0 and buyer == c["ubn"]:
                code, other_tax = "22", True    # a receipt that states tax and names the client: held (G6)
        notes: list[tuple[str, dict]] = []
        note = lambda k, **kw: notes.append((k, kw))      # noqa: E731
        if any(e["rule_id"] == "PERIOD_MISMATCH" and (e.get("params") or {}).get("kind") in ("late", "old") for e in exs):
            missing = missing + ["period"]
        if "VOID_ON_PLATFORM" in ids:
            missing = missing + ["void"]
        buyer_unsure = any(e["rule_id"] in ("READ_REVIEW", "UBN_CHECKSUM") and "buyer_ubn" in (e.get("evidence_fields") or [])
                           for e in exs)
        if still_unread(d):
            # not read at all (a damaged image, a reader error): a person keys it in from the paper
            status, code, ded = "HOLD", "", ""
            note("unread")
        elif "UTILITY_BILL_PLATFORM" in ids:
            # never an input line from paper: the utility's e-invoice comes in with the platform download
            status, code, ded, tax = "NOT_IN_FILE", "", "", 0
            note("utility")
        elif "IN_PLATFORM" in ids:
            status, code, ded = "NOT_IN_FILE", "", ""
            note("platform")
            if "S19_NONDEDUCTIBLE" in ids:
                note("platform_art19")
        elif code is None and f.get("doc_type") is None and f.get("invoice_no") and buyer == c["ubn"]:
            status, code, ded = "HOLD", "", ""
            note("type")
        elif code is None:
            status, ded = "NOT_IN_FILE", ""
            note("expense")
        elif kind is None and not buyer and any(e["rule_id"] == "BUYER_PRESUMED" for e in exs):
            status, ded = "HOLD", ""
            note("presumed")
        elif kind is None and not buyer:
            status, code, ded = "NOT_IN_FILE", "", ""
            note("no_buyer")
        elif buyer and buyer != c["ubn"] and buyer_unsure:
            # one digit misread is enough to make it another company's: a person looks before its tax is given up
            status, code, ded = "HOLD", "", ""
            missing = missing + ["buyer"]
            note("buyer_unsure", v=buyer)
        elif buyer and buyer != c["ubn"]:
            status, code, ded = "NOT_IN_FILE", "", ""
            note("other_buyer")
        else:
            # a ticket carries no buyer UBN (Art. 38(1)(10)); in the input record the buyer is the filer
            ded = "3" if "S19_NONDEDUCTIBLE" in ids else "1"
            blocking = [e for e in exs if is_blocking(e)]
            no_ticket_no = kind == "transport_ticket" and "invoice_no" in missing
            status = ("HOLD" if blocking or other_tax or no_ticket_no or zero_tax or kind == "customs_payment"
                      else "READY")
            if no_ticket_no:
                note("ticket_no")
            if blocking:
                held = sorted({e["rule_id"] for e in blocking})
                note("resolve", rules=", ".join(held))
            if zero_tax:
                note("zero_tax")
            if net != f.get("net"):
                note("from_total")
            if other_tax:
                note("other_tax")
            if kind == "transport_ticket":
                note("ticket")
                if any(e["rule_id"] == "TRANSPORT_TICKET" and e["severity"] == "hold" for e in exs):
                    note("ticket_far")
            if kind == "customs_payment":
                note("customs")
            if any(e["rule_id"] == "S19_NONDEDUCTIBLE" and e["severity"] == "warning" for e in exs):
                note("art19")
            if any(e["rule_id"] == "PERIOD_MISMATCH" and e["severity"] == "warning" for e in exs):
                note("prior")
        if not code:
            net = f.get("net")      # no tax worked out for this line, so no net either
        if status == "NOT_IN_FILE":
            missing = []
            if "SEVERAL_INVOICES" in ids:     # the invoice that was not read may be this client's
                status = "HOLD"
                note("several")
        # what the reason's name alone does not say to the bookkeeper
        for k in ("seller_ubn", "buyer_ubn"):
            chk = ubn.check(f.get(k) or "")
            if chk.well_formed and not chk.valid_new and k not in missing:
                note("ubn_bad", field=k, v=f[k])
        if any(e["rule_id"] == "AMOUNT_MISMATCH" and (e.get("params") or {}).get("kind") == "rate" for e in exs):
            note("tax_rate")
        fa = rules.fixed_asset_reason(rules.net_amount(f.get("net"), f.get("tax") if f.get("tax") is not None
                                                       else (tax or None), total),
                                      [i.get("desc") or "" for i in f.get("items") or []])
        if fa and code:
            note("asset")
        ag = d.get("agent") or {}
        if ag.get("status") == "verified" and not ag.get("overridden"):    # agent.py: proposed by the agent, code-checked
            for k, v in (ag.get("accepted") or {}).items():
                ev = "+".join(((ag.get("checks") or {}).get(k) or {}).get("evidence") or [])
                note("agent", field=k, ev=ev, old=(ag.get("machine") or {}).get(k), new=v)
        for k, fix in (d.get("corrections") or {}).items():    # corrections.py: a reviewer typed the value from the paper
            note("corrected", field=k, who=fix.get("user") or "reviewer", old=fix.get("old"), new=fix.get("new"))
        out.append(({
            "client_id": d["client_id"], "client_ubn": c["ubn"], "doc_id": d["doc_id"], "status": status,
            "status_label": STATUS_LABEL[status],
            "format_code_格式代號": code, "deduction_code_扣抵代號": ded,
            "tax_type_課稅別": "1" if code and not zero_tax else "",
            "invoice_no": "" if "UTILITY_BILL_PLATFORM" in ids else (f.get("invoice_no") or ""),
            "date": f.get("date") or "", "date_roc": _roc(f.get("date")),
            "seller_ubn": f.get("seller_ubn") or "", "buyer_ubn": f.get("buyer_ubn") or "",
            "net": net if net is not None else "", "tax": tax if code else "",
            "total": f.get("total") if f.get("total") is not None else "",
            "fixed_asset_hint": fa or "",
            "exceptions": " ".join(ids), "note": note_en(notes), "notes": notes,
        }, missing))
    return out


SUMMARY_COLUMNS = ["client_id", "client_ubn", "period_start", "period_end", "small_business_receipts_total",
                   "small_business_receipts_n", "small_business_receipts_on_hold_n", "note"]


def period_summary(result: dict, review: dict[str, dict] | None = None) -> list[dict]:
    """Per client, this filing period: total of the small-business plain receipts (printed 免用統一發票, no tax).

    The 401 return's input total (進項總金額) must include it (401 filling instructions (十一)); these receipts carry no
    input tax, so they are never input lines. Receipts dated outside the client's period are left out, and so are those a
    reviewer left out or deferred; those still on hold (e.g. a possible duplicate nobody has decided on) are counted but
    also reported, so the bookkeeper can take them out."""
    decided = {k: v["decision"] for k, v in (review or {}).items()}
    clients = {c["id"]: c for c in result["clients"]}
    held = {e["doc_id"] for e in result["exceptions"]
            if e["rule_id"] in BLOCKING or e.get("severity") in ("hold", "review")}
    acc = {cid: {"total": 0, "n": 0, "held": 0} for cid in clients}
    for d in result["docs"]:
        f, c = d["fields"], clients[d["client_id"]]
        if decided.get(d["doc_id"]) in ("exclude", "defer"):
            continue
        if (not d.get("small_business_receipt") or f.get("doc_type") != "receipt" or f.get("tax")
                or f.get("total") is None):
            continue
        per = c.get("period") or [None, None]
        if f.get("date") and per[0] and per[1] and not (per[0] <= f["date"] <= per[1]):
            continue
        a = acc[d["client_id"]]
        a["total"] += int(f["total"])
        a["n"] += 1
        a["held"] += d["doc_id"] in held and d["doc_id"] not in decided
    out = []
    for cid, c in clients.items():
        a = acc[cid]
        per = c.get("period") or ["", ""]
        out.append({"client_id": cid, "client_ubn": c.get("ubn", ""), "period_start": per[0], "period_end": per[1],
                    "small_business_receipts_total": a["total"], "small_business_receipts_n": a["n"],
                    "small_business_receipts_on_hold_n": a["held"],
                    "note": "small-business plain receipts total this period: include it in the 401 input total "
                            "(進項總金額); not an input-tax line"
                            + (f"; {a['held']} of them still on hold" if a["held"] else "")})
    return out


_FORMULA_START = ("=", "+", "-", "@", chr(9), chr(13))


def cell_safe(v):
    """A text cell that a spreadsheet would run as a formula (it starts with = + - @ or a tab / CR; the text comes from
    the receipt via OCR and the model) gets a leading apostrophe, so Excel shows it as text. Numbers are unchanged."""
    return "'" + v if isinstance(v, str) and v.startswith(_FORMULA_START) else v


def safe_rows(data: list[dict]) -> list[dict]:
    return [{k: cell_safe(v) for k, v in r.items()} for r in data]


def write_csv(result: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:   # BOM so Excel opens the Chinese headers
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(safe_rows(rows(result)))
    return path


def reviewed_csv_text(result: dict, review: dict[str, dict]) -> str:
    """The same CSV with the reviewers' decisions applied and three review columns (web app export)."""
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS + REVIEW_COLUMNS, lineterminator="\r\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(safe_rows(reviewed_rows(result, review)))
    return "﻿" + buf.getvalue()


def write_summary_csv(result: dict, path: Path, review: dict[str, dict] | None = None) -> Path:
    """export_summary.csv: one line per client and period (period_summary)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SUMMARY_COLUMNS)
        w.writeheader()
        w.writerows(period_summary(result, review))
    return path


# ---------------------------------------------------------------------------------------------------------------
# Fixed-width input (進項) records of the VAT media filing file (營業人進、銷項資料檔, BAN.TXT)
#
# Layout source: 營業稅電子資料申報繳稅作業要點, 第十八點(一) (record length 81, file name = the filer's 8-digit UBN
# + ".TXT"), 第二十點 (field meanings and codes) and 附件五 (field positions), version amended 民國113年04月12日,
# 台財資字第1130001073號令, MOF law system https://law-out.mof.gov.tw/LawContent.aspx?id=GL009478
# (附件五: https://law-out.mof.gov.tw/Download.ashx?FileID=46520&id=GL009478&type=LAW), read on 2026-11-02.
#
# Position (1-based, inclusive)  Field                         Type      What Ledger Room writes
#   1-2    格式代號                    X(2)      21 / 22 / 25 / 28 from rows()
#   3-11   申報營業人稅籍編號          X(9)      from the caller's tax_reg_no map (assigned by the tax office;
#                                                 not derivable from the UBN, so it is never guessed)
#  12-18   流水號                      X(7)      0000001, 0000002, ... per file, never repeated
#  19-21   資料所屬年度 (ROC)          9(3)      year of the voucher date
#  22-23   資料所屬月份                9(2)      month of the voucher date
#  24-31   買受人統一編號              X(8)      the client's UBN (an input voucher's buyer is the filer)
#  32-39   銷售人統一編號              X(8)      seller UBN
#  40-49   發票字軌 X(2) + 號碼 9(8)   or 其他憑證號碼 X(10) for a format-22 voucher that is not a uniform invoice
#          format 28 (海關代徵營業稅繳納證): 32-35 spaces, 36-49 繳納證號碼 X(14) (第二十點: 十四位文數字; 附件五)
#  50-61   銷售金額                    9(12)     net; for a two-part cash-register invoice and an employee's travel
#                                                 ticket the tax-inclusive total (第二十點(十五)1(3)); for format 28
#                                                 the 營業稅稅基 printed on the certificate (第二十點(十四))
#  62      課稅別                      X(1)      1 (taxable); a line with tax 0 is left out, its 課稅別 is not known
#  63-72   營業稅額                    9(10)     tax; 0 when the amount field already includes tax (第二十點(十七))
#  73      扣抵代號                    X(1)      1 or 3 from rows(); 2 / 4 (fixed assets) are set by the bookkeeper
#  74-78   空白                        X(5)      spaces
#  79      特種稅額稅率                X(1)      space (input record)
#  80      彙加註記／分攤註記          X(1)      space (no aggregation, no sharing)
#  81      通關方式註記                X(1)      space (input record)
#
# Padding: 9(n) fields are right-aligned and zero-filled on the left (stated in 第二十點(十四)(十五)(十七)); X(n) fields
# are left-aligned and space-filled (the usual COBOL picture convention; the regulation does not spell it out).
# The file is ASCII (第十七點). The record separator is CRLF here (MS-DOS / Windows, 第十七點); the regulation does not
# name the separator, so check it against the MOF checking program before relying on it.
# Not verified: this output has not been run through the MOF checking program, imported into accounting software, or
# compared with paper vouchers by a bookkeeper. eval/media_file_check.py checks it against the layout independently.
# ---------------------------------------------------------------------------------------------------------------
MEDIA_RECORD_LEN = 81
MEDIA_SOURCE = ("營業稅電子資料申報繳稅作業要點 第十八、二十點及附件五（民國113年04月12日修正，台財資字第1130001073號令）"
                " https://law-out.mof.gov.tw/LawContent.aspx?id=GL009478")
_UNIFORM_NO = _re.compile(r"^[A-Z]{2}\d{8}$")
_OTHER_NO = _re.compile(r"^[0-9A-Z]{1,10}$")
_CUSTOMS_NO = _re.compile(r"^[0-9A-Z]{14}$")


def _x(v: str, n: int) -> str:
    v = v or ""
    if len(v) > n:
        raise ValueError(f"{v!r} longer than X({n})")
    return v.ljust(n)


def _9(v: int, n: int) -> str:
    if v is None or int(v) < 0:
        raise ValueError(f"9({n}) field needs a non-negative integer, got {v!r}")
    s = str(int(v))
    if len(s) > n:
        raise ValueError(f"{v!r} longer than 9({n})")
    return s.zfill(n)


def media_record(*, fmt: str, tax_reg_no: str, serial: int, date: str, buyer_ubn: str, seller_ubn: str,
                 voucher_no: str, amount: int, tax: int, deduction: str, tax_type: str = "1") -> str:
    """One 81-character input record. Raises ValueError for anything the layout cannot hold."""
    if not _re.fullmatch(r"\d{9}", tax_reg_no or ""):
        raise ValueError(f"稅籍編號 must be 9 digits, got {tax_reg_no!r}")
    y, m, _ = date.split("-")
    if fmt == "28":
        # 海關代徵營業稅繳納證: no seller; positions 32-35 blank, 36-49 the 14-character certificate number
        if not _CUSTOMS_NO.match(voucher_no or ""):
            raise ValueError(f"繳納證號碼 must be 14 letters / digits, got {voucher_no!r}")
        seller_and_voucher = " " * 4 + voucher_no
    else:
        if not _re.fullmatch(r"\d{8}", seller_ubn or ""):
            raise ValueError(f"seller UBN must be 8 digits, got {seller_ubn!r}")
        if _UNIFORM_NO.match(voucher_no or ""):
            voucher = voucher_no                     # 發票字軌 X(2) + 發票(起)號碼 9(8)
        elif fmt == "22" and _OTHER_NO.match(voucher_no or ""):
            voucher = _x(voucher_no, 10)             # 其他憑證號碼 X(10)
        else:
            raise ValueError(f"voucher number {voucher_no!r} does not fit format {fmt}")
        seller_and_voucher = _x(seller_ubn, 8) + voucher
    rec = (_x(fmt, 2) + _x(tax_reg_no, 9) + _9(serial, 7) + _9(int(y) - 1911, 3) + _9(int(m), 2)
           + _x(buyer_ubn, 8) + seller_and_voucher + _9(amount, 12) + _x(tax_type, 1) + _9(tax, 10)
           + _x(deduction, 1) + " " * 5 + " " + " " + " ")
    assert len(rec) == MEDIA_RECORD_LEN, len(rec)
    return rec


def media_records(result: dict, tax_reg_no: dict[str, str], *, include_hold: bool = False,
                  review: dict[str, dict] | None = None) -> tuple[dict[str, list[str]], list[dict]]:
    """Input records per client UBN, from the same rows() as the CSV.

    Only READY lines go in (HOLD too when include_hold, for a dry look at the layout); NOT_IN_FILE never does.
    tax_reg_no maps client UBN -> 9-digit 稅籍編號. Returns ({client_ubn: [record, ...]}, skipped), where skipped
    lists lines left out with the reason (missing date, amount or voucher number), so nothing is dropped silently.
    """
    docs = {d["doc_id"]: d for d in result["docs"]}
    out: dict[str, list[str]] = {}
    skipped: list[dict] = []
    for r in rows(result, review):
        if r["status"] == "NOT_IN_FILE" or (r["status"] == "HOLD" and not include_hold):
            continue
        cu = r["client_ubn"]
        if cu not in tax_reg_no:
            raise ValueError(f"no 稅籍編號 for client UBN {cu}; pass it in tax_reg_no (never guessed)")
        d = docs[r["doc_id"]]
        f, kind = d["fields"], doc_voucher_kind(d)
        # 第二十點(十五)1(3): a two-part register invoice and an employee's travel ticket go in with the tax-inclusive
        # total and tax 0 (the 401 return computes their tax); 1(4) / (十四): other vouchers net + tax
        incl = r["format_code_格式代號"] == "22" and (f.get("doc_type") == "two_part_register"
                                                    or kind == "transport_ticket")
        amount = f.get("total") if incl else r["net"]
        tax = 0 if incl else r["tax"]
        no = voucher_no(f, kind) if r["format_code_格式代號"] == "28" else (r["invoice_no"] or "").upper()
        reason = None
        if not r["date"]:
            reason = "no date"
        elif not r["tax_type_課稅別"]:
            reason = "課稅別 not known (tax is 0): key it by hand"
        elif amount in ("", None) or tax in ("", None):
            reason = "no amount or tax"
        try:
            if reason is None:
                rec = media_record(fmt=r["format_code_格式代號"], tax_reg_no=tax_reg_no[cu],
                                   serial=len(out.get(cu, [])) + 1, date=r["date"],
                                   buyer_ubn=r["buyer_ubn"] or cu,   # a ticket has no buyer UBN: the filer is the buyer
                                   seller_ubn=r["seller_ubn"], voucher_no=no,
                                   amount=int(amount), tax=int(tax), deduction=r["deduction_code_扣抵代號"])
                out.setdefault(cu, []).append(rec)
        except ValueError as e:
            reason = str(e)
        if reason:
            skipped.append({"doc_id": r["doc_id"], "status": r["status"], "reason": reason})
    return out, skipped


def write_media_txt(result: dict, out_dir: Path, tax_reg_no: dict[str, str], *, include_hold: bool = False,
                    newline: str = "\r\n") -> tuple[list[Path], list[dict]]:
    """Write one <client UBN>.TXT per client (第十八點(一): file name = the filer's UBN). ASCII, 81 characters a line."""
    recs, skipped = media_records(result, tax_reg_no, include_hold=include_hold)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for ubn, lines in sorted(recs.items()):
        p = out_dir / f"{ubn}.TXT"
        p.write_bytes("".join(line + newline for line in lines).encode("ascii"))
        paths.append(p)
    return paths, skipped


def main(argv=None):
    """python -m ledger_room.export data/out/runs/<run id> --tax-reg taxreg.json [--out DIR] [--include-hold]
    taxreg.json: {"<client UBN>": "<9-digit 稅籍編號>", ...} from the firm's own client records."""
    import argparse
    import json
    ap = argparse.ArgumentParser(description="Write <client UBN>.TXT input records (81 characters) for a run")
    ap.add_argument("run_dir")
    ap.add_argument("--tax-reg", required=True, help="JSON map of client UBN -> 9-digit tax registration number")
    ap.add_argument("--out", default=None, help="default: <run_dir>/media_txt")
    ap.add_argument("--include-hold", action="store_true", help="also write HOLD lines (layout check only, not for filing)")
    a = ap.parse_args(argv)
    run = Path(a.run_dir)
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    tax_reg = json.loads(Path(a.tax_reg).read_text(encoding="utf-8"))
    paths, skipped = write_media_txt(result, Path(a.out) if a.out else run / "media_txt", tax_reg,
                                     include_hold=a.include_hold)
    for p in paths:
        print(p)
    for s in skipped:
        print("skipped", s["doc_id"], s["status"], s["reason"])


if __name__ == "__main__":
    main()
