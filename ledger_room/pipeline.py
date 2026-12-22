"""Batch audit over a firm inbox: data/<set>/clients/<client>/<YYYY-MM>/*.jpg

read (OCR + VLM, cached) -> deterministic rules -> evidence crops -> hash-chained audit log.
Everything runs on the local machine; nothing is sent over the network.
"""
from __future__ import annotations

import getpass
import hashlib
import hmac
import json
import os
import platform as _platform_mod   # the name "platform" is audit()'s e-invoice platform switch
import re
import subprocess
import threading
import time
from datetime import date, datetime
from pathlib import Path

from PIL import Image

from . import export, intake, keys, rules
from . import ubn as ubnlib
from .reader import EXTRACT_PROMPT, TOTAL_ASK_KEY

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "out"
READER_VERSION = "r10"   # bump when post-processing changes so cached reads are redone
PII_RULE = {"label": "Bookkeepers' personal-data safeguard regulation Art. 19: keep personal-data usage records "
                     "and automated-equipment trail data, for at least five years",
            "url": "https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode=G0340165&flno=19"}

EVIDENCE = {
    "UBN_CHECKSUM": None,          # decided per exception (seller_ubn / buyer_ubn)
    "DUP_CROSS_MONTH": ["invoice_no", "total", "date"],
    "DUP_CROSS_CLIENT": ["invoice_no", "total", "date"],
    "S19_NONDEDUCTIBLE": ["items", "note"],
    "OVER_LIMIT": ["total"],
    "PERIOD_MISMATCH": ["date", "invoice_period"],
}


class UserError(Exception):
    """Something the person at the screen can fix. The message says what is wrong and what to do, in both languages."""
    code = "error"

    def __init__(self, zh: str, en: str, code: str | None = None):
        super().__init__(zh)
        self.zh, self.en, self.code = zh, en, code or self.code


class DiskError(UserError, OSError):
    code = "disk"


def disk_error(p: Path, e: OSError) -> DiskError:
    return DiskError(f"存不進硬碟（{Path(p).name}）。可能是硬碟滿了，或檔案被同步軟體、防毒軟體鎖住。"
                     f"清出空間、關掉那些軟體，再試一次。（{type(e).__name__}）",
                     f"Could not save to disk ({Path(p).name}). The disk may be full, or a sync or antivirus program may "
                     f"be holding the file. Free some space or close that program, then try again. ({type(e).__name__})")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_rev() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=5).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def unread_files(set_name: str) -> list[dict]:
    """Files in the inbox that are not read, and why (intake.scan), so a short count is never silent."""
    return intake.scan(set_name, DATA, OUT)[1]


def inbox_config(set_name: str) -> dict:
    """data/<set>/clients.json. utf-8-sig: Notepad may save it with a byte-order mark."""
    return json.loads((DATA / set_name / "clients.json").read_text(encoding="utf-8-sig"))


def inbox_problems(set_name: str) -> list[dict]:
    """What stops a check of this inbox, in words its owner can act on: [{"file", "zh", "en"}], [] when it can run.
    Looked at before the model is loaded: the same mistakes used to surface only after every voucher had been read."""
    cj, out = f"data/{set_name}/clients.json", []

    def bad(zh: str, en: str, file: str = cj) -> None:
        out.append({"file": file, "zh": f"{file}：{zh}", "en": f"{file}: {en}"})

    # its name becomes part of the run id and of file names (a measurement script may pass a path under data/)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", Path(set_name).name):
        bad("資料夾名稱只能用英文字母、數字、- 和 _，例如 my_company。把資料夾改名；要顯示的中文名稱寫在 clients.json 的 name。",
            "the folder name may only use letters, digits, - and _, for example my_company. Rename the folder and put the "
            "name to show in clients.json under name.", f"data/{set_name}")
    try:
        cfg = inbox_config(set_name)
    except UnicodeDecodeError:
        bad("檔案編碼不是 UTF-8。用記事本打開，按「另存新檔」，編碼選 UTF-8，再存一次。",
            "the file is not saved as UTF-8. Open it in Notepad, choose Save as, set Encoding to UTF-8 and save it again.")
        return out
    except json.JSONDecodeError as e:
        m = next((m for m in re.finditer(r",\s*[\]}]", e.doc) if m.start() <= e.pos <= m.end()), None)
        if m:
            n = e.doc.count("\n", 0, m.start()) + 1
            bad(f"第 {n} 行最後多了一個逗號，把那個逗號刪掉。", f"line {n} ends with one comma too many; delete that comma.")
        else:
            line = (e.doc.split("\n")[e.lineno - 1:e.lineno] or [""])[0].strip()[:60]
            bad(f"第 {e.lineno} 行附近的格式不對：{line} 。看這一行和上一行，是不是少了逗號、引號或括號，或用了全形符號。",
                f"something is wrong near line {e.lineno}: {line} . Look at this line and the one above for a missing comma, "
                "quote or bracket, or a full-width symbol.")
        return out
    except OSError as e:
        bad(f"檔案打不開（{type(e).__name__}）。看看是不是被別的程式鎖住。",
            f"the file cannot be opened ({type(e).__name__}). Another program may be holding it.")
        return out
    clients = cfg.get("clients") if isinstance(cfg, dict) else None
    if not isinstance(clients, list) or not clients or not all(isinstance(c, dict) for c in clients):
        bad("裡面沒有客戶清單（clients）。照範本 data/範本/my_company/clients.json 的樣子寫。",
            "there is no client list (clients). Follow the template data/範本/my_company/clients.json.")
        return out
    ids: list[str] = []
    for i, c in enumerate(clients, 1):
        cid = c.get("id")
        zh, en = f"第 {i} 家客戶", f"client no. {i}"
        if not isinstance(cid, str) or not cid.strip():
            bad(f'{zh}沒有 id。加上 "id": "A01"，要和 clients 裡的資料夾名稱一樣。',
                f'{en} has no id. Add "id": "A01", the same as its folder name under clients.')
        else:
            zh, en = f"客戶 {cid} ", f"client {cid}"
            if cid in ids:
                bad(f"{zh}寫了兩次，id 不能重複。", f"{en} is listed twice; every id must be different.")
            ids.append(cid)
        if not (isinstance(c.get("ubn"), str) and re.fullmatch(r"[0-9]{8}", c["ubn"])):
            bad(f'{zh}的 ubn（統一編號）要是 8 個數字，前後有引號，例如 "ubn": "12345675"。',
                f'the ubn of {en} must be 8 digits in quotes, for example "ubn": "12345675".')
        try:
            a, b = c["period"]
            ok = a <= b and all(date.fromisoformat(x).isoformat() == x for x in (a, b))
        except (KeyError, TypeError, ValueError):
            ok = False
        if not ok:
            bad(f'{zh}{"的 period（申報期別）看不懂" if c.get("period") else "沒有寫 period（申報期別）"}。'
                '寫成 "period": ["2026-11-01", "2026-12-31"]，第一個是起日、第二個是迄日。',
                f'the period of {en} is {"not readable" if c.get("period") else "missing"}. Write it as '
                '"period": ["2026-11-01", "2026-12-31"], first day then last day.')
        pol = c.get("policy", {})
        nums = dict(pol) if isinstance(pol, dict) else {"policy": pol}
        nums |= {k: c[k] for k in ("annual_manufacturing_expenses", "annual_operating_expenses") if c.get(k) is not None}
        for k, v in nums.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                bad(f"{zh}的 {k} 要直接寫數字，不加引號，也不加千分位逗號，例如 2000。",
                    f"{k} of {en} must be a plain number, without quotes or a thousands comma, for example 2000.")
    if len(ids) == len(clients):
        for cid in sorted({d["client_id"] for d in load_inbox(set_name)[1]} - set(ids)):
            bad(f"clients.json 裡沒有這家客戶。把資料夾改名成清單裡的 id（{'、'.join(ids[:5])}），或在 clients.json 加一家 id 是 {cid} 的客戶。",
                f"this client is not in clients.json. Rename the folder to one of the ids there ({', '.join(ids[:5])}), or add "
                f"a client with the id {cid}.", f"data/{set_name}/clients/{cid}")
    return out


def load_inbox(set_name: str) -> tuple[dict, list[dict]]:
    cfg = inbox_config(set_name)
    clients = {c["id"]: c for c in cfg["clients"]}
    return clients, intake.scan(set_name, DATA, OUT)[0]


UNCONFIRMED = {"model-only", "unconfirmed"}

# Strict reading (docs/strict.md, fixed 2026-11-07 before the real_tw2 run): a value that goes into the filing
# file is accepted without a person only when two independent sources agree (OCR text, a model reading, a check digit).
STRICT = os.environ.get("LEDGER_STRICT_READ") == "1"
STRICT_CONFIRMED = {"ocr-confirmed", "ocr-confirmed (second reader)",
                    "person",           # typed in by a reviewer from the paper (corrections.py)
                    "agent-verified"}   # proposed by the agent and checked by code against a non-model source (agent.py)
UBN_ONE_READING = {"ocr-role", "ocr", "snapped"}   # one OCR reading: the check digit is the second source


_TRACKS = None


def issued_prefixes(d: str | None) -> set[str] | None:
    """MOF-issued invoice prefixes (字軌) for the month of date d (YYYY-MM-DD), purchase formats 21/22/25.
    None when the table has no entry for that month (ledger_room/data/invoice_tracks.json)."""
    global _TRACKS
    if not d:
        return None
    if _TRACKS is None:
        p = Path(__file__).parent / "data" / "invoice_tracks.json"
        _TRACKS = json.loads(p.read_text(encoding="utf-8"))["periods"] if p.exists() else {}
    y, m = int(d[:4]), int(d[5:7])
    per = _TRACKS.get(f"{y - 1911:03d}{m:02d}")
    return {x for v in per.values() for x in v} if per else None


def strict_uncertain(f: dict, prov: dict, ocr_lines: list | None = None, model_reply: str | None = None) -> dict:
    """Fields strict reading sends to a person: {field: provenance}. Empty when every filed value has two sources.
    ocr_lines and model_reply (the model's raw reply) let a value count as confirmed when OCR and the model agree
    even though the reconciliation code labelled it otherwise:
    - date: the model's date is one of the dates OCR found on the page (OCR found several, so the label was model-only);
    - invoice number: the model gave the same 8 digits without the letters, and the OCR letters are a prefix the MOF
      issued for that month (the issued-prefix list is the second source for the letters, like a check digit)."""
    out = {}
    obj = None
    if model_reply:
        from . import normalize as N
        obj = N.parse_json_loose(model_reply) or {}
    lines = None
    if ocr_lines:
        from .reader import Line, ocr_tokens
        lines = [Line(l["id"], l["text"], tuple(l["box"]), l["conf"]) for l in ocr_lines]
    inv = f.get("invoice_no")
    if inv and prov.get("invoice_no") not in STRICT_CONFIRMED:
        ok = False
        if obj is not None and len(str(inv)) == 10:
            said = str(obj.get("no") or "").upper()
            letters = "".join(ch for ch in said if ch.isalpha())
            digits = "".join(ch for ch in said if ch.isdigit())
            issued = issued_prefixes(f.get("date"))
            ok = (digits == str(inv)[2:] and letters in ("", str(inv)[:2]) and issued is not None
                  and str(inv)[:2] in issued)
        if not ok:
            out["invoice_no"] = prov.get("invoice_no") or "unconfirmed"
    dt = f.get("date")
    if dt and prov.get("date") not in STRICT_CONFIRMED:
        ok = False
        if obj is not None and lines is not None:
            from . import normalize as N
            said = N.parse_date(obj.get("date"))
            ok = (said is not None and str(said)[:10] == str(dt)[:10]
                  and str(dt)[:10] in {str(x)[:10] for x, _ in ocr_tokens(lines)[1]})
        if not ok:
            out["date"] = prov.get("date") or "unconfirmed"
    for k in ("seller_ubn", "buyer_ubn"):
        v, p = f.get(k), prov.get(k)
        if not v or p in STRICT_CONFIRMED or str(p).startswith("zoom-vote"):
            continue
        if p in UBN_ONE_READING and len(str(v)) == 8 and str(v).isdigit() and ubnlib.is_valid_new(str(v)):
            continue
        out[k] = p or "unconfirmed"
    # "no invoice number needed" rests on the voucher type; a type only the model gave is one source
    if prov.get("doc_type") == "model-only" and f.get("doc_type") == "receipt" and not f.get("invoice_no"):
        out["doc_type"] = "model-only"
    return out


def tax_voucher_kind(f: dict, ocr_lines: list | None = None) -> str | None:
    """transport_ticket / customs_payment (rules.other_voucher_kind) from the OCR text and the read fields."""
    ocr_text = " ".join(l["text"] for l in (ocr_lines or []))
    return rules.other_voucher_kind(ocr_text + " " + rules.fields_text(f), f.get("doc_type"))


def to_rule_doc(d: dict, f: dict, prov: dict | None = None, ocr_lines: list | None = None,
                model_reply: str | None = None) -> rules.Doc:
    prov = prov or {}
    ocr_text = " ".join(l["text"] for l in (ocr_lines or []))
    # a utility bill prints an earlier period's e-invoice number: it is not this document's number (duplicates, platform)
    utility = rules.utility_bill(ocr_text + " " + rules.fields_text(f))
    # a three-part invoice always has a box for the buyer's UBN: an empty one is not read yet, unless a person emptied it
    no_buyer = f.get("doc_type") == "triplicate_invoice" and not f.get("buyer_ubn") and prov.get("buyer_ubn") != "person"
    return rules.Doc(
        doc_kind="utility_bill" if utility else rules.voucher_kind(ocr_text, rules.norm_invoice_no(f.get("invoice_no"))),
        small_business_receipt=rules.small_business_receipt(ocr_text),
        tax_voucher_kind=tax_voucher_kind(f, ocr_lines), air_or_sea=rules.air_or_sea(ocr_text),
        uncertain={**{k: prov[k] for k in ("seller_ubn", "buyer_ubn", "total") if prov.get(k) in UNCONFIRMED},
                   **({"buyer_ubn": prov.get("buyer_ubn") or "not found"} if no_buyer else {}),
                   **(strict_uncertain(f, prov, ocr_lines, model_reply) if STRICT else {})},
        doc_id=d["doc_id"], client_id=d["client_id"], month=d["month"], doc_type=f.get("doc_type"),
        invoice_no=None if utility else rules.norm_invoice_no(f.get("invoice_no")),
        date=date.fromisoformat(f["date"]) if f.get("date") else None,
        invoice_period=f.get("invoice_period"),
        seller_name=f.get("seller_name"), seller_ubn=f.get("seller_ubn"),
        buyer_name=f.get("buyer_name"), buyer_ubn=f.get("buyer_ubn"),
        items=[rules.Item(i.get("desc") or "", i.get("qty"), i.get("amount")) for i in f.get("items", [])],
        net=f.get("net"), tax=f.get("tax"), total=f.get("total"), note=f.get("note"),
        model_category=f.get("category"),
    )


class AuditLog:
    """Append-only JSONL. Each entry carries the SHA-256 of the previous one and an HMAC-SHA256 under the operator key
    (keys.py). The plain hash chain only shows accidental damage: someone who can write the disk can recompute it.
    The HMAC makes an edit, insertion or deletion detectable by whoever holds the key, as long as the key is not on
    the same disk as the log. Neither stops someone who holds both.
    Lines are written ASCII-only (\\uXXXX escapes) so a logged value can never split an entry over two lines; the hashed
    and MAC'd body is unchanged. A MAC'd head record (last seq and hash) kept in the secrets folder makes a removed tail
    detectable: verify_detail(path, key, head=True) adds tail_ok."""

    def __init__(self, path: Path, key: bytes | None = None, append: bool = False):
        self.path = path
        self.key = key if key is not None else keys.audit_key()
        self.prev = "0" * 64
        self.seq = 0
        self.size = path.stat().st_size if append and path.exists() else 0     # what this object has read or written
        self.lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._rpath = str(path.resolve())
        self.head_path = AuditLog.head_path(path)
        problem = {}
        if append and path.exists() and path.stat().st_size:
            lines = AuditLog.lines(path)
            good = -1
            for i in range(len(lines) - 1, -1, -1):
                try:
                    e = json.loads(lines[i])
                    self.prev, self.seq = str(e["hash"]), int(e["seq"])
                    good = i
                    break
                except (ValueError, KeyError, TypeError):
                    continue
            if good < len(lines) - 1:     # unreadable tail: continue after the last readable entry and say so
                problem["unreadable_lines"] = len(lines) - 1 - good
        elif not (append and path.exists()):
            try:
                path.write_text("", encoding="utf-8")
            except OSError as e:
                raise disk_error(path, e) from e
        if append:
            hd = AuditLog._read_head(self.head_path, self.key, self._rpath)
            if hd is False:
                problem["head"] = "head record unreadable or its MAC does not match"
            elif hd is not None and (hd["seq"] > self.seq or (hd["seq"] == self.seq and hd["hash"] != self.prev)):
                problem.update(head_seq=hd["seq"], head_hash=hd["hash"], last_seq=self.seq)
        if problem:
            self.add("log_tail_broken", note="the log on disk does not end where it last ended; continuing after the "
                                             "last readable entry", **problem)

    @staticmethod
    def lines(path: Path) -> list[str]:
        """Entries split on "\\n" only (str.splitlines would also split on U+2028, U+0085 ... inside old lines)."""
        ls = path.read_text(encoding="utf-8", errors="replace").split("\n")
        if ls and ls[-1] == "":
            ls.pop()
        return ls

    @staticmethod
    def head_path(path: Path) -> Path:
        return keys.secrets_dir() / "log_heads" / f"{hashlib.sha256(str(Path(path).resolve()).encode('utf-8')).hexdigest()}.json"

    @staticmethod
    def _head_mac(key: bytes, rpath: str, seq: int, h: str) -> str:
        return hmac.new(key, f"ledger-room log head|{rpath}|{seq}|{h}".encode("utf-8"), hashlib.sha256).hexdigest()

    @staticmethod
    def _read_head(hp: Path, key: bytes, rpath: str):
        """None: no head record. False: unreadable or wrong MAC. Else {"seq", "hash"}."""
        if not hp.exists():
            return None
        try:
            r = json.loads(hp.read_text(encoding="utf-8"))
            seq, h = int(r["seq"]), str(r["hash"])
            if r.get("log") != rpath or not hmac.compare_digest(str(r["mac"]), AuditLog._head_mac(key, rpath, seq, h)):
                return False
            return {"seq": seq, "hash": h}
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _write_head(self) -> None:
        rec = {"log": self._rpath, "seq": self.seq, "hash": self.prev,
               "mac": AuditLog._head_mac(self.key, self._rpath, self.seq, self.prev)}
        try:
            self.head_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.head_path.with_name(f"{self.head_path.name}.{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps(rec), encoding="utf-8")
            tmp.replace(self.head_path)
        except OSError:
            pass    # the log itself is written; a missed head update only weakens the tail check

    def _catch_up(self) -> None:
        """Another Ledger Room on the same folder may have written since: go on after its last entry, if it carries our MAC.
        Anything else at the end is left alone, and verify_detail reports it."""
        try:
            e = json.loads(AuditLog.lines(self.path)[-1])
            h, m = e.pop("hash"), e.pop("mac")
            body = json.dumps(e, ensure_ascii=False, sort_keys=True).encode("utf-8")
            if hmac.compare_digest(m, hmac.new(self.key, body, hashlib.sha256).hexdigest()) and e["seq"] > self.seq:
                self.seq, self.prev = e["seq"], h
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass

    def add(self, event: str, **kw) -> None:
        with self.lock:
            if self.path.exists() and self.path.stat().st_size != self.size:
                self._catch_up()
            e = {"seq": self.seq + 1, "ts": datetime.now().astimezone().isoformat(timespec="seconds"), "event": event, **kw,
                 "prev": self.prev}
            body = json.dumps(e, ensure_ascii=False, sort_keys=True).encode("utf-8")
            e["hash"] = hashlib.sha256(body).hexdigest()
            e["mac"] = hmac.new(self.key, body, hashlib.sha256).hexdigest()
            size = self.path.stat().st_size if self.path.exists() else 0
            try:
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(e, ensure_ascii=True, sort_keys=True) + "\n")
            except OSError as err:
                try:
                    os.truncate(self.path, size)      # a full disk can leave half a line, which would break the chain
                except OSError:
                    pass
                raise disk_error(self.path, err) from err
            self.size = self.path.stat().st_size
            self.seq, self.prev = e["seq"], e["hash"]     # after the write: a failed entry must not use up a number
            self._write_head()

    @staticmethod
    def verify_detail(path: Path, key: bytes | None = None, head: bool = False) -> dict:
        """chain_ok: hashes link up. mac_ok: every entry's HMAC matches `key` (None when no key was given).
        n: entries checked before the first failure. head=True with a key: when a head record exists for this log,
        also tail_ok (False when the log ends before the last entry the head recorded, or is missing or empty).
        unsigned=True: no entry carries a MAC (logged before signing was added); only the hash chain was checked."""
        prev = "0" * 64
        n = 0
        mac_ok = None if key is None else True
        seen: dict = {}
        res = None
        all_lines = AuditLog.lines(path) if path.exists() else []
        # A log written before HMAC signing existed has no "mac" on any line: check the hash chain only and say so.
        # One mac-less line among signed ones is still a mismatch (stripping one entry's MAC does not hide an edit).
        unsigned = bool(all_lines) and not any('"mac":' in x for x in all_lines)
        if unsigned:
            key = None
        for line in all_lines:
            try:
                e = json.loads(line)
                h = e.pop("hash")
                m = e.pop("mac", None)
                body = json.dumps(e, ensure_ascii=False, sort_keys=True).encode("utf-8")
                linked = e["prev"] == prev and hashlib.sha256(body).hexdigest() == h
                mac_good = key is None or (isinstance(m, str) and
                                           hmac.compare_digest(m, hmac.new(key, body, hashlib.sha256).hexdigest()))
            except (ValueError, KeyError, TypeError, AttributeError):
                linked = mac_good = False
            if not linked:
                res = {"chain_ok": False, "mac_ok": False if key else None, "n": n}
                break
            if not mac_good:
                res = {"chain_ok": True, "mac_ok": False, "n": n}
                break
            seen[e.get("seq")] = h
            prev = h
            n += 1
        if res is None:
            res = {"chain_ok": True, "mac_ok": None if unsigned else mac_ok, "n": n}
        if unsigned:
            res["unsigned"] = True
        if head and key is not None:
            hd = AuditLog._read_head(AuditLog.head_path(path), key, str(Path(path).resolve()))
            if hd is not None:
                res["tail_ok"] = bool(hd) and seen.get(hd["seq"]) == hd["hash"]
        return res

    @staticmethod
    def verify(path: Path, key: bytes | None = None) -> tuple[bool, int]:
        r = AuditLog.verify_detail(path, key)
        return r["chain_ok"] and r["mac_ok"] is not False, r["n"]


def cache_key(img_sha: str, model_id: str, raw: bool = False) -> str:
    """raw = OCR lines + the model's reply (depends on prompt and model only);
    final = after post-processing (also depends on READER_VERSION)."""
    if raw:
        h = hashlib.sha256((EXTRACT_PROMPT + model_id).encode("utf-8")).hexdigest()[:12]
        return f"{img_sha[:24]}_{h}_raw"
    h = hashlib.sha256((EXTRACT_PROMPT + READER_VERSION + TOTAL_ASK_KEY + model_id).encode("utf-8")).hexdigest()[:12]
    return f"{img_sha[:24]}_{h}"


def read_failed(reason: str, detail: str, sha: str | None = None) -> dict:
    """The read record for a document that could not be read: no rules run on it; a person checks it (READ_REVIEW)."""
    return {"read_failed": {"reason": reason, "detail": detail[:300]}, "fields": {}, "provenance": {}, "boxes": {},
            "timing": {}, "image_size": None, "ocr_lines": [], "sha256": sha, "cached": False}


def _read_json(p: Path) -> dict | None:
    """A cached read, or None when there is none or a power cut left it damaged (the document is then read again)."""
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def unread(docs: list[dict], model_id: str) -> list[str]:
    """Doc ids without a cached read by this model: the ones a check needs the model for."""
    out = []
    for d in docs:
        try:
            cp = OUT / "cache" / f"{cache_key(sha256_file(d['path']), model_id)}.json"
        except OSError:
            cp = None
        if cp is None or _read_json(cp) is None:
            out.append(d["doc_id"])
    return out


def read_docs(docs: list[dict], reader=None, *, cache=True, progress=None, model_id: str | None = None,
              reuse: set[str] | None = None, reread: set[str] | None = None, on_error: str = "raise") -> dict[str, dict]:
    """reuse: doc ids whose cached read may be used even when cache is False (resuming an interrupted check: the
    documents it had already read are not read again). reread: doc ids read again even though cache is True.
    on_error="hold" (the web app): with a reader loaded, one document that cannot be read (a damaged image, a reader
    error) becomes read_failed() and the batch goes on; the default "raise" lets a caller with its own retry
    (eval/bench_concurrency.py) see the error. A read that cannot be saved (DiskError) always stops the batch: every
    document after it would fail the same way, and none of them is unreadable."""
    cdir = OUT / "cache"
    cdir.mkdir(parents=True, exist_ok=True)
    out = {}
    for i, d in enumerate(docs):
        res = None
        try:
            if "source" in d:
                intake.picture(d["source"], DATA, OUT)
                src_sha = sha256_file(intake.split_page(d["source"])[0])
            sha = sha256_file(d["path"])
        except intake.Unreadable as e:      # the file itself: trying again does not help, so it never stops the batch
            res = read_failed(e.reason, e.detail)
        except OSError as e:
            if reader is None or on_error != "hold":
                raise
            res = read_failed("file_unreadable", f"{type(e).__name__}: {e}")
        if res is not None:
            out[d["doc_id"]] = res
            if progress:
                progress(i + 1, len(docs), d["doc_id"], res)
            continue
        mid = reader.model_id if reader else (model_id or "Qwen3.5-2B-int4-ov")
        cp = cdir / f"{cache_key(sha, mid)}.json"
        rp = cdir / f"{cache_key(sha, mid, raw=True)}.json"
        use_cache = (cache or d["doc_id"] in (reuse or ())) and d["doc_id"] not in (reread or ())
        res = _read_json(cp) if use_cache else None
        if res is not None:
            res["cached"] = True
        else:
            if reader is None:
                raise RuntimeError(f"no cached read for {d['doc_id']} and no reader loaded")
            try:
                raw = _read_json(rp) if use_cache else None
                raw_cached = raw is not None
                if raw is None:
                    raw = reader.read_raw(d["path"])
                    _write_atomic(rp, json.dumps(raw, ensure_ascii=False))
                res = reader.read(d["path"], raw)
                if raw.pop("_dirty", False):   # the reader asked a follow-up question (the total): keep its answer
                    _write_atomic(rp, json.dumps(raw, ensure_ascii=False))
            except Exception as e:     # one bad image must not stop the batch: a person looks at this one
                if on_error != "hold" or isinstance(e, DiskError):
                    raise
                res = read_failed("read_error", f"{type(e).__name__}: {e}", sha)
            else:
                res["sha256"] = sha
                res["cached"] = raw_cached
                _write_atomic(cp, json.dumps(res, ensure_ascii=False))
        if "source" in d:
            res["source_sha256"] = src_sha
        out[d["doc_id"]] = res
        if progress:
            progress(i + 1, len(docs), d["doc_id"], res)
    return out


def _write_atomic(p: Path, text: str) -> None:
    """Write then rename, so a reader in another thread (or a crash) never sees half a cache file. Tried three times:
    on Windows an antivirus scan can hold a file for a moment."""
    tmp = p.with_name(f"{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    for left in (2, 1, 0):
        try:
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(p)
            return
        except OSError as e:
            if not left:
                raise disk_error(p, e) from e
            time.sleep(0.2)


def crop_evidence(img_path: Path, box, out_path: Path, pad: int = 18) -> list[int] | None:
    if not box:
        return None
    im = Image.open(img_path)
    x0, y0, x1, y1 = box
    b = [max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad)]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.crop(b).save(out_path)
    return b


def audit(set_name: str, reader=None, *, run_id: str | None = None, cache=True, progress=None,
          registry=None, operator: str | None = None, model_id: str | None = None, read_fn=None,
          platform_invoices: set[str] | dict[str, set[str]] | None = None,
          platform_void: set[str] | dict[str, set[str]] | None = None, platform: str | None = None,
          reuse: set[str] | None = None, reread: set[str] | None = None, resumed_from: str | None = None,
          on_read_error: str = "raise", agent=None, agent_replay: bool = False, agent_progress=None) -> dict:
    """registry: optional business-registration lookup (registry.py); the evaluation never passes one.
    read_fn: replaces read_docs (same signature), e.g. tiered.TieredReader.read_docs for the two-card mode.
    platform_invoices: invoice numbers already in the e-invoice platform download for this period (one set, or
    {client_id: set}); a photographed voucher with one of them is left out of the file (rules.run_rules). Default none.
    platform_void: numbers the platform marks 作廢, same shapes; a photographed voucher with one is held.
    platform="auto": load both from data/platform/<client UBN>/ for each client's own period (the web app does this;
    the evaluation does not, so its scores are unchanged). Explicit platform_invoices / platform_void win.
    reuse / resumed_from: resuming an interrupted check (the web app): the documents it had read come from the cache.
    reread: documents read again even when a cached read exists (read_docs).
    agent: an agent.Agent (the 27B with tools) that looks at the held documents; code checks what it proposes and a
    document whose reasons all go away is "agent-verified" (agent.py). agent_replay: without a loaded agent, use the
    agent runs stored for these documents (cache) and check them again. Neither: no agent step, and the result says so."""
    problems = inbox_problems(set_name)
    if problems:
        raise UserError("\n".join(p["zh"] for p in problems), "\n".join(p["en"] for p in problems), "inbox")
    clients, docs = load_inbox(set_name)
    not_read = unread_files(set_name)
    platform_records = None
    if platform == "auto":
        from . import einvoice_platform
        issued, void = einvoice_platform.platform_hooks_by_client(clients)
        # input records, only to tell whether a utility bill's e-invoice is already in the download
        platform_records = {c["id"]: einvoice_platform.load_client(c, c.get("period"))["input"]
                            for c in clients.values()}
        platform_invoices = issued if platform_invoices is None else platform_invoices
        platform_void = void if platform_void is None else platform_void
    run_id = run_id or f"{set_name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    rdir = OUT / "runs" / run_id
    log = AuditLog(rdir / "audit_log.jsonl")
    log.add("run_start", run_id=run_id, inbox=f"data/{set_name}", n_docs=len(docs), operator=operator or getpass.getuser(),
            host=_platform_mod.node(), code_rev=git_rev(), reader_version=READER_VERSION,
            model=reader.model_id if reader else f"cache ({model_id or 'Qwen3.5-2B-int4-ov'})", device=reader.device if reader else "cache",
            network="none: OCR and model run locally (OpenVINO); no outbound requests", basis=PII_RULE,
            registry=registry.label if registry is not None else None,
            **({"unread": [{"file": u["file"], "reason": u["reason"]} for u in not_read]} if not_read else {}),
            **({"resumed_from": resumed_from, "reused_reads": len(reuse or ())} if resumed_from else {}))
    t0 = time.time()
    reads = (read_fn or read_docs)(docs, reader, cache=cache, progress=progress, model_id=model_id,
                                   **({"reuse": reuse} if reuse else {}), **({"reread": reread} if reread else {}),
                                   **({"on_error": on_read_error} if read_fn is None else {}))
    # a read_fn may mark a document it could not read at all ({"read_failed": {"reason", "detail"}}, e.g. the
    # reader process died on it twice): no rules run on it, it goes to a person as READ_REVIEW with that reason
    failed = {d["doc_id"]: reads[d["doc_id"]]["read_failed"] for d in docs if reads[d["doc_id"]].get("read_failed")}
    for d in docs:
        r = reads[d["doc_id"]]
        log.add("doc_read", doc_id=d["doc_id"],
                sha256=r.get("sha256") or (None if r.get("read_failed") else sha256_file(d["path"])),
                # sha256 is the picture that was read; for a converted one, the client's own file as well
                **({"source_sha256": r["source_sha256"]} if "source_sha256" in r else {}),
                model=r.get("model"), device=r.get("device"), cached=r.get("cached", False),
                seconds=r["timing"].get("total_s"), provenance=r.get("provenance"),
                **({"tier": r["tier"]} if "tier" in r else {}),
                **({"read_failed": failed[d["doc_id"]]} if d["doc_id"] in failed else {}))
    rule_kw = dict(registry=registry, platform_invoices=platform_invoices, platform_void=platform_void,
                   platform_records=platform_records)

    def rule_pass(rd: dict) -> tuple[list, list]:
        rdocs_ = [to_rule_doc(d, rd[d["doc_id"]]["fields"], rd[d["doc_id"]]["provenance"],
                              rd[d["doc_id"]].get("ocr_lines"), rd[d["doc_id"]].get("raw"))
                  for d in docs if d["doc_id"] not in failed]
        excs_ = rules.run_rules(rdocs_, clients, **rule_kw)
        for d in docs:   # tiered mode: the second reader's process died before re-reading this document
            crash = (rd[d["doc_id"]].get("tier") or {}).get("second_reader_crashed")
            if crash:
                excs_.append(rules.Exception_(d["doc_id"], d["client_id"], "READ_REVIEW", "review",
                                              "The second reader stopped before it could re-read this document "
                                              f"({crash}); check it by eye.", ["total"], confidence="low"))
            f = failed.get(d["doc_id"])
            if f:
                excs_.append(rules.Exception_(d["doc_id"], d["client_id"], "READ_REVIEW", "review",
                                              f"This document was not read ({f.get('reason')}: {f.get('detail')}); "
                                              "check it by eye.", [], confidence="low"))
        return rdocs_, excs_

    rdocs, excs = rule_pass(reads)
    by_id = {d["doc_id"]: d for d in docs}

    def ex_dict(e, rd: dict) -> dict:
        ed = e.to_dict()
        if e.rule_id == "READ_REVIEW" and e.doc_id in failed:
            ed["reason"] = failed[e.doc_id].get("reason")
        r = rd[e.doc_id]
        fields = EVIDENCE.get(e.rule_id) or e.evidence_fields
        ev = []
        for f in fields:
            box = r["boxes"].get(f)
            if not box:
                continue
            slug = e.doc_id.replace("/", "_").replace(".jpg", "")
            cp = rdir / "crops" / f"{slug}_{f}.png"
            b = crop_evidence(by_id[e.doc_id]["path"], box, cp)
            ev.append({"field": f, "value": r["fields"].get(f) if f != "items" else
                       "; ".join(i["desc"] for i in r["fields"].get("items", [])),
                       "box": b, "crop": str(cp.relative_to(OUT)).replace("\\", "/"),
                       "provenance": r["provenance"].get(f)})
        ed["evidence"] = ev
        ed["image"] = f"{set_name}/clients/{e.doc_id}"
        ed["image_size"] = r.get("image_size")
        return ed

    # the agent: the 27B with tools looks at the held documents, code checks every value it proposes (agent.py)
    agent_recs: dict[str, dict] = {}
    agent_info = {"ran": agent is not None, "replay": agent is None and agent_replay,
                  "model": getattr(agent, "model_id", None), "device": getattr(agent, "device", None)}
    if agent is not None or agent_replay:
        from . import agent as agent_mod
        t_ag = time.time()
        agent_recs = agent_mod.process([d for d in docs if d["doc_id"] not in failed], reads,
                                       {r.doc_id: r for r in rdocs}, excs, clients, agent,
                                       cache_dir=OUT / "cache" / "agent", use_cache=cache or agent is None,
                                       rules_kw=rule_kw, progress=agent_progress)
        excs0, reads0 = excs, reads
        if any(v["status"] == "verified" for v in agent_recs.values()):
            for _ in range(3):
                ok = {k: v for k, v in agent_recs.items() if v["status"] == "verified"}
                fixed = dict(reads0)
                for k, v in ok.items():
                    r = dict(reads0[k])
                    r["fields"] = {**r["fields"], **v["accepted"]}
                    r["provenance"] = {**r["provenance"], **{f: agent_mod.PROVENANCE for f in v["accepted"]}}
                    fixed[k] = r
                rdocs, excs = rule_pass(fixed)
                reads = fixed
                # judged one at a time; with all the fixes in, a cleared document must still be clear (a duplicate)
                again = {e.doc_id for e in agent_mod.held(excs) if e.doc_id in ok}
                if not again:
                    break
                for k in again:
                    agent_recs[k]["status"] = "held"
                    agent_recs[k]["still_held_for"] = [f"{e.rule_id}:{','.join(e.evidence_fields)}"
                                                       for e in agent_mod.held(excs, k)] + ["after-other-fixes"]
        for k, v in agent_recs.items():
            # the reasons it was held for, as a person would have seen them (kept when the agent clears it)
            v["held_exceptions"] = [ex_dict(e, reads0) for e in excs0
                                    if e.doc_id == k and e.severity in agent_mod.HELD_SEVERITY]
            if v["status"] != "verified":
                v["accepted_not_applied"] = v["accepted"]     # checked, but the document still goes to a person
                v["accepted"] = {}
        agent_info.update(seconds=round(time.time() - t_ag, 2), tried=len(agent_recs),
                          verified=sum(v["status"] == "verified" for v in agent_recs.values()),
                          replayed=sum(bool(v.get("replayed")) for v in agent_recs.values()),
                          models=sorted({v.get("model") for v in agent_recs.values() if v.get("model")}))
    out_ex = []
    for e in excs:
        ed = ex_dict(e, reads)
        out_ex.append(ed)
        log.add("exception", doc_id=e.doc_id, rule_id=e.rule_id, severity=e.severity,
                citations=[c["url"] for c in ed["citations"] if c["url"]])
    if agent_recs:
        from . import agent as agent_mod
        for k, v in sorted(agent_recs.items()):
            log.add("agent_check", **agent_mod.log_entry(k, v))
    rdoc_by_id = {r.doc_id: r for r in rdocs}
    elapsed = round(time.time() - t0, 2)
    per_doc_read = [reads[d["doc_id"]]["timing"].get("total_s") for d in docs]
    per_doc_read = [x for x in per_doc_read if x is not None]
    summary = {
        "run_id": run_id, "set": set_name, "n_docs": len(docs), "n_exceptions": len(out_ex),
        "by_rule": {rid: sum(1 for e in out_ex if e["rule_id"] == rid) for rid in rules.ISSUE_TYPES},
        "n_review": sum(1 for e in out_ex if e["rule_id"] == "READ_REVIEW"),
        "n_warning": sum(1 for e in out_ex if e["severity"] == "warning"),
        "by_client": {cid: sum(1 for e in out_ex if e["client_id"] == cid) for cid in clients},
        "elapsed_s": elapsed,
        "mean_read_s": round(sum(per_doc_read) / len(per_doc_read), 2) if per_doc_read else None,
        "unreadable_fields": sum(1 for d in docs for v in reads[d["doc_id"]]["provenance"].values() if v in UNCONFIRMED),
        "agent": agent_info,
    }
    log.add("run_end", **{k: v for k, v in summary.items() if k != "run_id"})
    result = {
        "synthetic": inbox_config(set_name).get("synthetic") is True, "summary": summary, "operator": operator or getpass.getuser(),
        "clients": list(clients.values()),
        "docs": [{"doc_id": d["doc_id"], "client_id": d["client_id"], "month": d["month"],
                  "image": f"{set_name}/clients/{d['doc_id']}", "fields": reads[d["doc_id"]]["fields"],
                  "provenance": reads[d["doc_id"]]["provenance"], "boxes": reads[d["doc_id"]]["boxes"],
                  "image_size": reads[d["doc_id"]].get("image_size"),
                  "timing": reads[d["doc_id"]]["timing"],
                  # voucher kind and 免用統一發票 come from the OCR text, which result.json does not keep: the export
                  # needs them (format code 22 / 28, the period's small-business receipt total)
                  "tax_voucher_kind": rdoc_by_id[d["doc_id"]].tax_voucher_kind if d["doc_id"] in rdoc_by_id else None,
                  "small_business_receipt": rdoc_by_id[d["doc_id"]].small_business_receipt if d["doc_id"] in rdoc_by_id else False,
                  **({"air_or_sea": True} if d["doc_id"] in rdoc_by_id and rdoc_by_id[d["doc_id"]].air_or_sea else {}),
                  **({"read_failed": failed[d["doc_id"]]} if d["doc_id"] in failed else {}),
                  **({"agent": agent_recs[d["doc_id"]]} if d["doc_id"] in agent_recs else {}),
                  **({"tier": reads[d["doc_id"]]["tier"]} if "tier" in reads[d["doc_id"]] else {})} for d in docs],
        "exceptions": out_ex,
        "rules": rules.RULES,
        "audit_log": str((rdir / "audit_log.jsonl").relative_to(OUT)).replace("\\", "/"),
        "export_media": str((rdir / "export_media.csv").relative_to(OUT)).replace("\\", "/"),
    }
    # 401 input total must include small-business plain receipts (G10): per client, this period
    result["summary"]["small_business_receipts"] = export.period_summary(result)
    result["export_summary"] = str((rdir / "export_summary.csv").relative_to(OUT)).replace("\\", "/")
    if platform == "auto":
        # the whole period: platform e-invoices (data/platform), earlier filings (data/filed) and this run's paper
        from . import period_check
        try:
            rep = period_check.check_period(clients, paper=result)
            result["period_check"] = {k: rep[k] for k in ("summary", "rules_run", "not_checked", "by_client",
                                                          "risk_ranking", "exceptions")}
        except Exception as e:   # the paper audit stands on its own; say why the period view is missing
            result["period_check"] = {"error": f"{type(e).__name__}: {e}"}
    export.write_csv(result, rdir / "export_media.csv")
    export.write_summary_csv(result, rdir / "export_summary.csv")
    # whole or not at all: the web app takes a run with a result.json as finished
    _write_atomic(rdir / "result.json", json.dumps(result, ensure_ascii=False, indent=1))
    return result


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="main")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--cache-only", action="store_true", help="do not load the model; use cached reads")
    args = ap.parse_args()
    reader = None
    if not args.cache_only:
        from .reader import Reader
        reader = Reader()
        print(f"model {reader.model_id} on {reader.device} (load {reader.load_s}s)")

    def prog(i, n, doc_id, res):
        t = res["timing"].get("total_s")
        print(f"[{i}/{n}] {doc_id} {'cached' if res.get('cached') else f'{t}s'}", flush=True)

    from .registry import load_default
    reg = load_default()
    if reg is not None:
        print(f"business register: {reg.label}")
    for u in unread_files(args.set):
        print(f"not read: {u['file']} ({u['reason']})")
    res = audit(args.set, reader, cache=not args.no_cache, progress=prog, registry=reg)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
