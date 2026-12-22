"""The .xlsx a person sends to the bookkeeper: the lines of the reviewed export (export.reviewed_rows), in Chinese.

The CSV of the same export keeps its column names and codes, for a program to import. Here a bookkeeper reads it: what to
do with each voucher first, the reasons in the words of the page (web/static/i18n.js), the codes of the 進項媒體申報檔 as they are.
"""
from __future__ import annotations

from . import privacy
from .voucher_export import xlsx_bytes

STATUS = {"READY": "這期要報", "HOLD": "還沒決定", "NOT_IN_FILE": "不用逐張報"}
PLATFORM = "電子發票平台"           # a line of the platform download (export.platform_rows): changed there, not entered here
DECISION = {"confirm": "照這樣報", "nondeductible": "不能扣稅", "exclude": "這張不報", "defer": "留到下期"}
# the same words as the page (i18n.js RULES_TEXT); tests/test_filing_sheet.py compares the two
RULE = {
    "UBN_CHECKSUM": "統一編號不對", "DUP_CROSS_MONTH": "同一張單據交了兩次", "DUP_CROSS_CLIENT": "兩家客戶有同一張",
    "S19_NONDEDUCTIBLE": "這張的稅可能不能扣", "OVER_LIMIT": "超過這家客戶設定的上限", "PERIOD_MISMATCH": "日期和期別對不上",
    "READ_REVIEW": "有欄位要對照紙本", "AMOUNT_MISMATCH": "金額對不起來", "ZERO_TAX": "稅額是 0",
    "SEVERAL_INVOICES": "一張圖有兩張以上發票", "BUYER_NOT_CLIENT": "買方不是這家客戶", "BUYER_PRESUMED": "買方統一編號讀不到",
    "NOT_A_VOUCHER": "不是發票，也不是收據", "SMALL_RECEIPT_CAP": "免用統一發票的收據超過 3%",
    "UBN_NOT_REGISTERED": "查不到這個賣方", "RECEIPT_TAX_UNVERIFIED": "收據上的稅可能不能扣",
    "TRANSPORT_TICKET": "交通票：稅用總額算", "CUSTOMS_KEY_BY_HAND": "海關繳納證要自己輸入", "FIXED_ASSET_HINT": "可能是固定資產",
    "VOID_ON_PLATFORM": "這張發票已經作廢", "UTILITY_BILL_PLATFORM": "水電帳單：用電子發票報", "IN_PLATFORM": "電子發票裡已經有這張",
    "DUP_PRIOR_FILING": "以前報過或匯出過", "PLATFORM_AMOUNT_DIFF": "照片和電子發票的金額不同",
    "PLATFORM_RECORD_CONFLICT": "電子發票有兩筆，金額不同",
}
FIELD = {"doc_type": "憑證種類", "invoice_no": "發票號碼", "date": "日期", "invoice_period": "發票期別", "seller_name": "賣方",
         "seller_ubn": "賣方統一編號", "buyer_name": "買方", "buyer_ubn": "買方統一編號", "net": "銷售額", "tax": "稅額",
         "total": "總計", "tax_type": "課稅別", "customs_cert_no": "繳納證號碼", "items": "品項",
         "period": "這一期可以報的日期", "void": "沒有作廢的發票",
         "buyer": "這家客戶的買方統一編號"}      # export.missing_fields
# export.NOTES in Chinese. The decision (d_...) has a column of its own.
NOTES_ZH = {
    "unread": "照片讀不到，要看紙本自己輸入",
    "utility": "水電帳單，稅用平台上的電子發票報，帳單留著當付款證明",
    "platform": "電子發票平台的檔案裡已經有，不重複輸入",
    "platform_art19": "品項看起來可能不能扣稅，請確認平台檔案裡這張的扣抵代號（營業稅法第 19 條）",
    "type": "看不出是哪一種憑證，請照紙本選",
    "expense": "沒有進項稅額可以扣，只能當費用憑證",
    "presumed": "買方統一編號讀不到，請看紙本",
    "buyer_unsure": "買方統一編號讀到 {v}，不是這家客戶，但沒有把握讀對，請看紙本",
    "no_buyer": "沒有買方統一編號，只能當費用憑證",
    "other_buyer": "買方統一編號不是這家客戶",
    "ticket_no": "票號沒讀到，請自己輸入（媒體申報檔要有憑證號碼）",
    "resolve": "還沒決定的問題：{rules_zh}",
    "zero_tax": "稅額是 0，課稅別要自己填（2 零稅率、3 免稅），或更正稅額",
    "from_total": "紙本沒印稅額，銷售額和稅額是用總計算出來的",
    "other_tax": "收據上有稅額，要先確認它是財政部核定的「載有稅額之其他憑證」才能扣（營業稅法施行細則第 38 條第 1 項第 13 款）",
    "ticket": "交通票，稅額是總額 × 5 ÷ 105，請確認是員工出差",
    "ticket_far": "飛機或船的票：國內線有稅可以扣，去離島的也是；國際線（營業稅法第 7 條第 5 款）和從離島出發的票沒有",
    "customs": "海關繳納證（格式 28），14 碼的繳納證號碼和稅額要自己輸入",
    "art19": "可能不能扣稅，先填代號 3；買來賣的或做生意要用到的才能扣，請客送禮和員工福利不行（營業稅法第 19 條）",
    "art19_claimed": "程式提醒過可能不能扣稅，審核的人確認過用途，改成可以扣（營業稅法第 19 條）",
    "prior": "以前期別的憑證，延到這一期扣（營業稅法施行細則第 29 條）",
    "several": "還沒決定的問題：一張圖有兩張以上發票",
    "ubn_bad": "{field_zh} {v} 不合編碼規則，可能讀錯，也可能紙本就印錯",
    "tax_rate": "銷售額加稅額等於總計，但稅額不是銷售額的 5%",
    "asset": "可能是固定資產（8 萬元以上，或品名像設備），扣抵代號請確認要不要改成 2（不能扣的改 4）",
    "agent": "{field_zh}第一次讀成 {old}，AI 重看後改成 {new}",
    "corrected": "{field_zh}照紙本改成 {new}（程式讀成 {old}）",
    "missing": "還缺：{fields_zh}",
    "p_line": "這張在電子發票平台的檔案裡，不用再輸入一次",
    "p_confirm": "平台檔案裡的這張不用改",
    "p_nondeductible": "請把平台檔案裡這張的扣抵代號改成 3",
    "p_exclude": "請把這張從平台檔案裡拿掉",
    "p_defer": "這一期先把這張從平台檔案裡拿掉，下期再報",
}

# heading, width, whether the text wraps
COLUMNS = [("客戶", 18, 1), ("結果（記帳士請再確認）", 13, 0), ("發票號碼", 13, 0), ("日期", 11, 0), ("賣方統一編號", 11, 0),
           ("銷售額", 11, 0), ("稅額", 9, 0), ("總計", 11, 0), ("格式代號", 6, 0), ("扣抵代號", 6, 0), ("課稅別", 6, 0),
           ("問題", 24, 1), ("決定", 10, 0), ("備註", 50, 1), ("買方統一編號", 11, 0),
           ("民國日期", 9, 0), ("誰決定的", 10, 0), ("照片", 32, 0)]


def note_zh(notes: list[tuple[str, dict]]) -> str:
    out = []
    for k, kw in notes:
        if k not in NOTES_ZH:
            continue
        kw = dict(kw, rules_zh="、".join(RULE.get(x, x) for x in kw.get("rules", "").split(", ")),
                  fields_zh="、".join(FIELD.get(x, x) for x in kw.get("fields", "").split(", ")),
                  field_zh=FIELD.get(kw.get("field"), kw.get("field")))
        kw["old"] = "空白" if kw.get("old") in (None, "") else kw["old"]
        out.append(NOTES_ZH[k].format(**kw) + "。")
    return "".join(out)


def table(result: dict, rows: list[dict], names=None) -> list[list]:
    """rows: export.reviewed_rows(result, review). names: the personal names to mask in the free text; None = nothing is masked."""
    hide = (lambda v: v) if names is None else (lambda v: privacy.mask_text(v, names))
    who = {c["id"]: (c if names is None else privacy.mask_client(c, names)).get("name") or c["id"] for c in result["clients"]}
    out = [[h for h, _, _ in COLUMNS]]
    for r in rows:
        dec = r.get("review_decision") or ""
        ids = r["exceptions"].split()
        note = note_zh(r["notes"]) + (r.get("review_note") or "")
        by = r.get("reviewed_by") or ""
        by = "本機使用者" if by == "local" else by          # without accounts everyone is "local" (web/server.py)
        r = {k: "" if v is None else v for k, v in r.items()}
        res = "這期不報" if dec in ("exclude", "defer") else PLATFORM if r.get("platform") and r["status"] != "HOLD" else STATUS[r["status"]]
        out.append([who[r["client_id"]], res, r["invoice_no"], r["date"],
                    r["seller_ubn"], r["net"], r["tax"], r["total"], r["format_code_格式代號"], r["deduction_code_扣抵代號"],
                    r["tax_type_課稅別"], "、".join("沒有買方統一編號" if x == "BUYER_NOT_CLIENT" and not r["buyer_ubn"] else RULE.get(x, x) for x in ids), DECISION.get(dec, ""), hide(note),
                    r["buyer_ubn"], r["date_roc"], hide(by), PLATFORM if r.get("platform") else r["doc_id"]])
    return out


def xlsx(result: dict, rows: list[dict], names=None) -> bytes:
    return xlsx_bytes(table(result, rows, names), [w for _, w, _ in COLUMNS],
                      tuple(i for i, (_, _, wrap) in enumerate(COLUMNS) if wrap))
