"""Ledger Room local web app. Python standard library only; no external assets; works offline.

python -m web.server                 # http://127.0.0.1:8780, this machine only
python -m web.server --host 0.0.0.0 --cert cert.pem --key key.pem
                                     # office LAN over HTTPS: refuses to start until user accounts exist
                                     # (python -m web.users add); use --behind-tls-proxy instead of --cert/--key
                                     # when an HTTPS reverse proxy sits in front
python -m web.server --booth         # a show table: the guessing game and demo mode, nothing can be changed or saved

Access control (bookkeepers' safeguard regulation Arts. 15, 17 and 19):
  * binds to 127.0.0.1 unless told otherwise;
  * with accounts in users.json every request except the login page needs a session; roles admin / staff;
  * without accounts it runs as one local user and only on the loopback address;
  * an operation log (who logged in, ran, viewed, exported) is appended with the same HMAC chain as the audit log;
  * personal data in results, exports and logs is masked by default (Art. 17 顯示隱碼, ledger_room/privacy.py); a role
    in privacy.UNMASK_ROLES can unmask one run for UNMASK_S seconds after giving a reason, which is logged;
  * at start-up it warns when the data folder is on a volume without full-disk encryption (never blocks).
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import errno
import http.client
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import ssl
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # allow `python web/server.py`

from ledger_room import agent as agentlib  # noqa: E402
from ledger_room import (corrections, export, filing_sheet, get_model, intake, keys, period_check, pipeline, privacy, rules,  # noqa: E402
                         voucher_export)
from ledger_room.pipeline import DATA, OUT, AuditLog  # noqa: E402
from web import users as userdb  # noqa: E402

mimetypes.add_type("font/ttf", ".ttf")         # the bundled UI fonts (web/static/fonts, SIL OFL 1.1)

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "web" / "static"
JOBS: dict[str, dict] = {}
SESSIONS: dict[str, dict] = {}
FAILS: dict[str, list] = {}           # name -> [count incl. attempts in flight, locked_until]
IP_FAILS: dict[str, list] = {}        # client IP -> [count incl. attempts in flight, locked_until]
FAILS_LOCK = threading.Lock()
SESSION_S = 8 * 3600
MAX_FAILS, LOCK_S = 5, 300
MAX_IP_FAILS = 20
MAX_BODY = 10_000
CFG = {"users": {}, "local": True, "host": "127.0.0.1", "port": 8780, "tls": False, "secure": False, "booth": False}
RUN_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
OPLOG: AuditLog | None = None
_reader = None
_reader_lock = threading.Lock()
MODEL = {"since": None, "took_s": None, "error": None}   # the load that is running, or how the last one went
_agent = None                         # the review agent (27B with tools, ledger_room/agent.py), loaded with the reader
_agent_err: str | None = None
PUBLIC = {"/", "/index.html", "/favicon.ico", "/api/login", "/api/me", "/api/logout"}
ADMIN_ONLY = {"/api/audit-log", "/api/oplog"}
UNMASK: dict[tuple, float] = {}      # (user, session token, run) -> expiry of an unmask grant
UNMASK_S = 600
IMG_EXT = {".jpg", ".jpeg", ".png"}
ACTIVE: dict[str, str] = {}           # inbox -> id of the check running on it (one at a time per inbox)
RUN_LOCK = threading.Lock()
REVIEW_LOGS: dict[str, AuditLog] = {}  # run id -> its review log (decisions on held vouchers, exports)
REVIEW_LOCK = threading.Lock()
OVERRIDE_LOCK = threading.Lock()
RUNNING = {"queued", "loading model", "reading", "agent"}
RESUMABLE = RUNNING | {"stopped", "error"}     # in a job.json whose check is no longer running
UI_INBOXES = ROOT / "web" / "inboxes.json"
SAMPLES = DATA / "samples"            # finished checks of synthetic inboxes, in git (scripts/make_samples.py)
BOOTH_SET = "demo"                    # --booth shows this inbox only: none of its tax IDs belongs to a real business
BOOTH_REFUSAL = {"error": "show table mode: nothing can be changed or saved here", "code": "booth"}
BOX_CACHE: dict[str, dict] = {}       # run id -> runs/<run>/field_boxes.json (tight field boxes, drawing only)
BOX_LOCK = threading.Lock()


_HW: dict[str, str | None] = {}


def hardware_name() -> str | None:
    """The name of the device the loaded model runs on (OpenVINO FULL_DEVICE_NAME, e.g. an Arc Pro B70); None
    before the model is loaded or when the device does not say. Asked once per device."""
    dev = getattr(_reader, "device", None) if _reader is not None else None
    if not dev or ":" in dev or dev.upper().startswith(("AUTO", "MULTI", "HETERO")):
        return None
    if dev not in _HW:
        try:
            import openvino as ov
            _HW[dev] = str(ov.Core().get_property(dev, "FULL_DEVICE_NAME")) or None
        except Exception:
            _HW[dev] = None
    return _HW[dev]


def no_model() -> pipeline.UserError:
    env = os.environ.get("LEDGER_MODEL_DIR")
    return pipeline.UserError(
        ("找不到讀單據用的模型" + (f"（LEDGER_MODEL_DIR 指到 {env}，那裡沒有模型檔）" if env else "")
         + f"。在專案資料夾打開命令提示字元，執行這一行就會下載（約 2 GB，只有這一步要連網）：{get_model.COMMAND}"),
        ("The model that reads the vouchers is not on this computer" + (f" (LEDGER_MODEL_DIR points to {env}, which has "
                                                                        "no model files)" if env else "")
         + f". Open a command prompt in the project folder and run this line to download it (about 2 GB, the only step "
         f"that needs the internet): {get_model.COMMAND}"), "no_model")


def load_error(e: Exception) -> pipeline.UserError:
    if isinstance(e, MemoryError) or re.search(r"alloc|memory|OUT_OF_", str(e), re.I):
        return pipeline.UserError("記憶體不夠，模型載不進來。關掉用不到的程式和瀏覽器分頁，再按一次檢查。",
                                  "Not enough memory to load the model. Close programs and browser tabs you do not need, "
                                  "then start the check again.", "model_failed")
    why = f"{type(e).__name__}: {e}".split("\n")[0][:200]
    return pipeline.UserError(f"模型載不進來。先重新開機再試；還是不行，可能是模型檔沒下載完整，執行這一行會補齊：{get_model.COMMAND}"
                              f"（{why}）",
                              "The model could not be loaded. Restart the computer and try again; if that does not help, the "
                              f"download may be incomplete, and this line completes it: {get_model.COMMAND} ({why})",
                              "model_failed")


def warm_up(reader) -> None:
    """A blank page through OCR and the model (one token): otherwise the first voucher takes some seconds longer."""
    from PIL import Image
    from ledger_room.ocr import read_lines
    page = Image.new("RGB", (640, 896), "white")
    read_lines(page)
    reader.generate("1", page, max_new_tokens=1)


def get_reader():
    """The reader, loaded and warmed up the first time it is asked for (at start-up, main() asks in the background)."""
    global _reader
    with _reader_lock:
        if _reader is None:
            model_dir = get_model.find_model_dir()
            if not get_model.has_model(model_dir):
                raise no_model()
            MODEL.update(since=time.time(), error=None)
            try:
                from ledger_room.reader import Reader
                r = Reader(model_dir)
                warm_up(r)
                MODEL["took_s"] = round(time.time() - MODEL["since"], 1)
                _reader = r
            except Exception as e:
                MODEL["error"] = load_error(e)
                raise MODEL["error"] from e
            finally:
                MODEL["since"] = None
    return _reader


def model_status() -> dict:
    """Where the model is, for /api/status: no_model, not_loaded (only with --no-preload, or a model downloaded while
    the app was open), loading, ready or failed; seconds so far (loading) or in all (ready); what went wrong."""
    err, since = None, MODEL["since"]
    if _reader is not None:
        state, secs = "ready", MODEL["took_s"]
    elif since:
        state, secs = "loading", round(time.time() - since, 1)
    else:
        secs, err = None, MODEL["error"]
        if not get_model.has_model(get_model.find_model_dir()):
            err = no_model()
        state = {"no_model": "no_model", "model_failed": "failed"}[err.code] if err else "not_loaded"
    return {"state": state, "elapsed_s": secs, "error": err and err.zh, "error_en": err and err.en}


def get_agent():
    """The agent model, loaded on the first live check when this machine has one (agent.availability()); None when
    it has none or it failed to load (the check then runs without it and says so)."""
    global _agent, _agent_err
    if _agent is None and _agent_err is None and agentlib.availability()["available"]:    # else: no wait for the lock
        with _reader_lock:
            if _agent is None and _agent_err is None:
                try:
                    _agent = agentlib.Agent()
                except Exception as e:      # e.g. not enough card memory: the check goes on without the agent
                    _agent_err = f"{type(e).__name__}: {e}"[:300]
    return _agent


def agent_status() -> dict:
    """For /api/status: is the agent on this machine, loaded, where, and how much card memory this process holds."""
    av = agentlib.availability()
    out = {"available": av["available"] and _agent_err is None, "loaded": _agent is not None,
           "model": _agent.model_id if _agent is not None else av["model"],
           "device": _agent.device if _agent is not None else av["device"],
           "reason": "load_failed" if _agent_err else av["reason"], "error": _agent_err}
    if _agent is not None or _reader is not None:
        out["memory_gb"] = agentlib.card_memory_gb() or None
        out["load_s"] = getattr(_agent, "load_s", None)
    return out


def oplog(event: str, **kw) -> None:
    if OPLOG is not None:
        OPLOG.add(event, **kw)


def valid_run(run: str, allow_oplog: bool = False) -> bool:
    if allow_oplog and run == "oplog":
        return True
    return bool(RUN_RE.match(run or "")) and ".." not in run and run != "."


def safe_subpath(sub: str) -> bool:
    """A request sub-path under /static/, /img/ or /out/: plain '/'-separated names only (no empty, '.' or '..'
    segment, no backslash, colon or NUL, nothing that Windows would read as a drive or a UNC share)."""
    if not sub or sub.startswith("/") or any(c in sub for c in "\\:\0"):
        return False
    return all(seg not in ("", ".", "..") for seg in sub.split("/"))


def lexically_inside(p: Path, base: Path) -> bool:
    """Containment by string only: no filesystem access (resolve() on a UNC path would open it)."""
    try:
        a = os.path.normcase(os.path.normpath(str(p)))
        b = os.path.normcase(os.path.normpath(str(base)))
        return os.path.isabs(a) and os.path.commonpath([a, b]) == b
    except ValueError:      # different drives, or a UNC path against a drive path
        return False


def _hval(v) -> str:
    return str(v).replace("\r", "").replace("\n", "")


def attachment(name: str) -> str:
    name = _hval(name).replace('"', "")
    plain = name.encode("ascii", "ignore").decode("ascii")
    return f'attachment; filename="{plain}"' + ("" if plain == name else f"; filename*=UTF-8''{quote(name)}")


def sheet_name(run: str, result: dict, demo: bool = False) -> str:
    """申報檔_<the inbox's name>_<when>.xlsx: a file a bookkeeper gets from several companies, and more than once."""
    st = (result.get("summary") or {}).get("set") or run
    name = next((b["name"]["zh"] for b in inboxes() if b["set"] == st), st)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", re.sub(r"\s+", "", name)).strip("._") or st
    return f"申報檔_{name}_{time.strftime('%Y%m%d-%H%M')}{'_示範' if demo else ''}.xlsx"


def ui_config() -> dict:
    """web/inboxes.json: "inboxes" {set: {"zh", "en"}} in display order, "hidden" [sets left out on purpose]."""
    try:
        return json.loads(UI_INBOXES.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def open_inbox(set_name: str) -> tuple[dict, dict, list[dict]]:
    """(clients.json, clients, documents), all empty when clients.json is broken (pipeline.inbox_problems says how)."""
    try:
        return pipeline.inbox_config(set_name), *pipeline.load_inbox(set_name)
    except (OSError, ValueError, KeyError, TypeError):
        return {}, {}, []


def inboxes() -> list[dict]:
    """Every folder under data/ with a clients.json: the ones named in web/inboxes.json first, then the others.
    private_* and the hidden ones only show with --all-inboxes."""
    every, ui = CFG.get("all_inboxes") and not CFG["booth"], ui_config()
    names, hidden = {} if every else ui.get("inboxes", {}), ui.get("hidden", [])
    out = []
    for p in sorted(DATA.iterdir()) if DATA.exists() else []:
        if p.name == "out" or not (p / "clients.json").exists() or CFG["booth"] and p.name != BOOTH_SET:
            continue
        if p.name not in names and not every and (p.name in hidden or p.name.startswith("private_")):
            continue
        cfg, clients, docs = open_inbox(p.name)
        nm = names.get(p.name) or {"zh": cfg.get("name"), "en": cfg.get("name")}
        out.append({"set": p.name, "n_docs": len(docs), "n_clients": len(clients),
                    "layout_family": cfg.get("layout_family"), "synthetic": cfg.get("synthetic") is True,
                    "problems": pipeline.inbox_problems(p.name),
                    "name": {"zh": nm.get("zh") or p.name, "en": nm.get("en") or p.name}})
    order = list(names)
    return sorted(out, key=lambda b: order.index(b["set"]) if b["set"] in order else len(order))


def can_open_folder() -> bool:
    """Whether the page may ask for a folder in the file explorer: it opens on this computer, so only when the person at
    the page is the person at this computer."""
    return CFG["local"] and not CFG["booth"] and not CFG.get("proxy_hosts") and hasattr(os, "startfile")


def run_is_synthetic(run: str, result: dict) -> bool:
    """A run of a synthetic sample inbox: the inbox's clients.json says so. The result cannot say it instead: results
    written before 2026-12-23 are all marked synthetic, a real company's too."""
    st = str((result.get("summary") or {}).get("set") or (run[5:] if run.startswith("eval-") else run.split("-")[0]))
    return valid_run(st) and lexically_inside(DATA / st, DATA) and open_inbox(st)[0].get("synthetic") is True


def seed_samples() -> list[str]:
    """Copy the finished checks that ship with the program (data/samples) into data/out for each inbox that has none,
    so a fresh download shows results before any model is installed. An inbox with a check of its own is left alone."""
    done = []
    for src in sorted((SAMPLES / "runs").glob("*/result.json")):
        run, rd = src.parent.name, OUT / "runs"
        st = run.split("-")[0]
        if any(is_run_of(p.parent.name, st) for p in rd.glob(f"{st}-*/result.json")):
            continue
        tmp = rd / f".{run}.tmp"        # renamed when complete: a stopped copy is not taken for a finished check
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(src.parent, tmp)
        tmp.rename(rd / run)
        AuditLog(rd / run / "audit_log.jsonl").add("sample_copied", run_id=run)
        done.append(run)
    return done


def server_utc_offset_s():
    """Seconds the server's local clock is ahead of UTC (run ids are named in local time)."""
    import datetime
    return int(datetime.datetime.now().astimezone().utcoffset().total_seconds())


def public_job(job: dict) -> dict:
    out = {k: v for k, v in job.items() if not k.startswith("_") and k != "trace"}
    if job.get("status") == "loading model":
        out["model_elapsed_s"] = model_status()["elapsed_s"]
    return out


def save_job(job: dict) -> None:
    """runs/<run id>/job.json: where a check got to, written after every document, so a reload, a dropped connection
    or a server restart can show it and resume it (the documents already read come from the cache)."""
    rid = job.get("run_id")
    if not rid:
        return
    p = OUT / "runs" / rid / "job.json"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f"job.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(public_job(job) | {"done": job.get("_done", [])}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        pass     # progress on disk is a convenience; the check itself goes on


def is_run_of(name: str, set_name: str) -> bool:
    """Is this run folder a check of this inbox? By the whole name: acme-2's runs also start with "acme-"."""
    return re.match(re.escape(set_name) + r"-\d{8}-\d{6}(-|$)", name) is not None


def interrupted_runs(set_name: str) -> list[dict]:
    """Checks on this inbox that ended before the last document (stopped by a person, an error, or the app closed or
    crashed) and can be continued: job.json, no result.json, and no finished check since."""
    rd = OUT / "runs"
    live_ids = {j.get("run_id") for j in JOBS.values() if j.get("status") in RUNNING}
    out = []
    runs = [p for p in rd.glob(f"{set_name}-*") if is_run_of(p.name, set_name)] if rd.exists() else []
    when = len(set_name) + 16       # name-YYYYMMDD-HHMMSS; two in the same second: the one written to last is the newer
    for p in sorted(runs, key=lambda p: (p.name[:when], p.stat().st_mtime), reverse=True):
        if (p / "result.json").exists():
            break
        try:
            j = json.loads((p / "job.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        n_done = len(j.get("done") or [])
        if (j.get("status") not in RESUMABLE or j.get("run_id") in live_ids
                or (j["status"] not in RUNNING and not n_done)):       # nothing read yet: nothing to continue
            continue
        out.append({k: j.get(k) for k in ("run_id", "i", "n", "user", "started", "live", "status", "error", "error_en",
                                          "reread")} | {"n_done": n_done})
    return out[:3]


def keep_awake(on: bool) -> None:
    """Windows does not go to sleep by itself while a check runs. Windows ties this to the calling thread."""
    if os.name == "nt":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 1
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)))


class Stopped(Exception):
    """A person pressed Stop."""


def stop_check(job: dict) -> None:
    if job.get("stopping"):
        raise Stopped


def reader_for(job: dict):
    """get_reader() in a thread of its own, so that Stop works while the model loads (the load itself goes on)."""
    got: dict = {}

    def work():
        try:
            got["reader"] = get_reader()
        except Exception as e:
            got["error"] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.2)
        stop_check(job)
    if "error" in got:
        raise got["error"]
    return got["reader"]


def explain(e: Exception) -> pipeline.UserError:
    if isinstance(e, pipeline.UserError):
        return e
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EACCES, errno.EPERM):
        return pipeline.disk_error(Path(str(e.filename or "")), e)
    why = f"{type(e).__name__}: {e}"[:300]
    return pipeline.UserError(f"程式遇到沒料到的狀況。讀過的單據都留著，再按一次檢查會接著做；還是不行，把這段文字交給協助你的人：{why}",
                              "Something unexpected happened. The vouchers already read are kept, so starting the check again "
                              f"continues from there. If it happens again, pass this on to whoever helps you: {why}")


def run_job(job_id: str, set_name: str, live: bool, user: str, reuse: set[str] | None = None,
            resumed_from: str | None = None):
    job = JOBS[job_id]
    secs: list[float] = []
    reread_all = job.get("reread") is True
    again = {job["reread"]} - (reuse or set()) if isinstance(job.get("reread"), str) else set()
    keep_awake(True)
    try:
        reader = agent = None
        docs = pipeline.load_inbox(set_name)[1]
        model_id = Path(get_model.find_model_dir()).name
        job["n"] = len(docs)
        if live:
            todo = {d["doc_id"] for d in docs} - (reuse or set()) if reread_all else again
            todo = todo | set(pipeline.unread(docs, model_id))
            job.update(model=model_id, n_to_read=len(todo))
            if todo:        # everything already read: no need for the model, or to wait for it
                job["status"] = "loading model"
                save_job(job)
                reader = reader_for(job)
                job["model"], job["device"] = reader.model_id, reader.device
            agent = get_agent()
            job["agent"] = {"model": agent.model_id, "device": agent.device} if agent is not None else None
        job["status"] = "reading"
        save_job(job)

        def prog(i, n, doc_id, res):
            t = res["timing"].get("total_s")
            if t and not res.get("cached"):
                secs.append(t)
            job.update(i=i, n=n, doc_id=doc_id, last_s=t, cached=res.get("cached", False),
                       avg_s=round(sum(secs[-10:]) / len(secs[-10:]), 2) if secs else None,
                       n_failed=job.get("n_failed", 0) + bool(res.get("read_failed")))
            job["_done"].append(doc_id)
            save_job(job)
            stop_check(job)
            if not live:
                time.sleep(0.12)   # replay pacing so the progress is visible; reads come from cache

        ag_t: list[float] = []

        def agent_prog(i, n, doc_id, _rec):
            # the agent's turn on the held vouchers: its own counter, so the page does not sit at "50 of 50"
            ag_t.append(time.time())
            per = round((ag_t[-1] - ag_t[0]) / i, 1) if i and len(ag_t) > 1 else None
            job.update(status="agent", agent_i=i, agent_n=n, agent_avg_s=per,
                       **({"doc_id": doc_id} if doc_id else {}))
            save_job(job)
            stop_check(job)

        from ledger_room.registry import load_default
        # a document is read once: the cache is keyed by the image, the prompt and the model, so a changed one is read again
        res = pipeline.audit(set_name, reader, cache=not reread_all, progress=prog, registry=load_default(), operator=user,
                             platform="auto", run_id=job["run_id"], reuse=reuse, reread=again, resumed_from=resumed_from,
                             model_id=model_id if live else None,
                             on_read_error="hold", agent=agent, agent_progress=agent_prog,
                             # a replay (no model loaded) shows the agent runs stored for these documents, checked again
                             # by code; a live check without an agent model has no agent step, and says so
                             agent_replay=not live)
        job.update(status="done", summary=res["summary"], carried=carry_over_decisions(set_name, job["run_id"], res))
        save_job(job)
        oplog("run_done", user=user, run_id=job["run_id"], n_exceptions=res["summary"]["n_exceptions"])
    except Stopped:
        save_job(job | {"status": "stopped"})     # on disk first: once the page sees it stopped, it can be continued
        job["status"] = "stopped"
        oplog("run_stopped", user=job["stopping"], run_id=job["run_id"], n_done=len(job["_done"]), n=job["n"])
    except Exception as e:  # surface the error in the UI
        x = explain(e)
        failed = {"status": "error", "error": x.zh, "error_en": x.en, "error_code": x.code,
                  "trace": traceback.format_exc()[-2000:]}
        save_job(job | failed)
        job.update(failed)
        try:
            oplog("run_failed", user=user, run_id=job.get("run_id"), error=f"{type(e).__name__}: {e}"[:300])
        except pipeline.DiskError:
            pass     # the disk is what failed; the page already says so
    finally:
        keep_awake(False)
        with RUN_LOCK:
            if ACTIVE.get(set_name) == job_id:
                ACTIVE.pop(set_name, None)


def review_log(run: str) -> AuditLog:
    with REVIEW_LOCK:
        lg = REVIEW_LOGS.get(run)
        if lg is None:
            lg = REVIEW_LOGS[run] = AuditLog(OUT / "runs" / run / "review.jsonl", append=True)
        return lg


# These follow from the client's settings, not from the voucher: one that comes or goes says nothing new about the paper.
SETTINGS_RULES = {"PERIOD_MISMATCH", "OVER_LIMIT"}


def carry_over_decisions(set_name: str, run_id: str, result: dict) -> int:
    """A new check of the same inbox keeps what the reviewers did on the last check they worked on: the values they typed,
    the agent fixes they rejected and their decisions. Only for the same photo (SHA-256 in both audit logs): a typed value
    only over the same machine reading, a decision only when every reading, every rule and the filing period are the same as
    before. "Leave it out" and "don't claim the tax" also outlast a new period or client limit (SETTINGS_RULES): without them a
    tax a person had given up would be claimed. Each carried item is a new entry in this run's review log, naming the earlier run and who did it. A typed value that no
    longer sits on the same reading is not carried; the voucher then waits for a person. Returns the decisions carried."""
    rd = OUT / "runs"
    prev = None
    for p in sorted(rd.glob(f"{set_name}-*/review.jsonl"), reverse=True):
        if (p.parent.name != run_id and is_run_of(p.parent.name, set_name) and (p.parent / "result.json").exists()
                and any(e.get("event") in ("review", "correct", "agent_override") for e in review_entries(p.parent.name))):
            prev = p.parent.name
            break
    if prev is None:
        return 0
    old_dec, _ = review_state(prev)
    try:
        old = json.loads((rd / prev / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0

    def rules_by_doc(r: dict) -> dict[str, frozenset]:
        out: dict[str, set] = {}
        for e in r.get("exceptions", []) + (r.get("period_check") or {}).get("exceptions", []):
            out.setdefault(e.get("doc_id"), set()).add(e.get("rule_id"))
        return {k: frozenset(v) for k, v in out.items()}

    def by_id(r: dict) -> dict[str, dict]:
        return {d["doc_id"]: d for d in r.get("docs", []) if isinstance(d.get("fields"), dict)}

    def photos(run: str) -> dict[str, str]:
        return {e["doc_id"]: e.get("sha256") or f"unreadable in {run}" for e in review_entries(run, "audit_log.jsonl")
                if e.get("event") == "doc_read"}

    period_old, period_new = ({c["id"]: c.get("period") for c in r.get("clients", [])} for r in (old, result))

    def carry(event: str, was: dict, **kw) -> None:
        review_log(run_id).add(event, note=was.get("note") or "", user=was.get("user"), role="carried over",
                               carried_from=prev, **kw)

    sha_old, sha_new = photos(prev), photos(run_id)
    same_photo = {k for k in by_id(old).keys() & by_id(result).keys() if sha_old.get(k) == sha_new.get(k)}
    agent_old, agent_new = ({k: ((d.get("agent") or {}).get("accepted"), (d.get("agent") or {}).get("machine"))
                             for k, d in by_id(r).items()} for r in (old, result))
    for doc, o in overrides_of(prev).items():
        if doc in same_photo and agent_old[doc] == agent_new[doc]:
            carry("agent_override", o, doc_id=doc, action="reject", accepted=agent_new[doc][0], machine=agent_new[doc][1])
    docs_old, docs_new = by_id(base_result(old, prev)), by_id(base_result(result, run_id))
    n_fields, reread = 0, []
    for doc, cs in corrections_of(prev).items():
        for f, c in cs.items() if doc in same_photo else ():
            read = corrections.reading(docs_new[doc], f)
            if read == corrections.reading(docs_old[doc], f):
                carry("correct", c, doc_id=doc, field=f, old=read, new=c["new"], previous=read, corrected_at=c.get("ts"))
                n_fields += 1
            elif read != c["new"]:
                reread.append((doc, f, c["new"], read))
    if reread:      # no rule may object to the new reading, so say that a person had typed something else
        for doc, f, typed, read in reread:
            d = docs_new[doc]
            e = rules.Exception_(doc, d["client_id"], "READ_REVIEW", "review",
                                 f"On the earlier check a reviewer changed this field to {typed}; this time it was read as "
                                 f"{read}. Check it by eye.", [f], confidence="low")
            result["exceptions"].append({**e.to_dict(), "evidence": corrections._evidence(e, d), "image": d.get("image"),
                                         "image_size": d.get("image_size")})
        result["summary"]["n_exceptions"] = len(result["exceptions"])
        (rd / run_id / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    before, now = rules_by_doc(old), rules_by_doc(result)
    n = 0
    for doc, d in old_dec.items():
        if doc in docs_new:
            same = doc in same_photo and all(
                corrections.reading(docs_old[doc], f) == corrections.reading(docs_new[doc], f)
                for f in corrections.EDITABLE)
        else:
            same = doc in now               # a line of the platform download
        client = doc.split("/")[0]          # "next period" and "file it" were said about the period of that check
        was, is_ = before.get(doc, frozenset()), now.get(doc, frozenset())
        if same and (was - SETTINGS_RULES == is_ - SETTINGS_RULES if d["decision"] in ("exclude", "nondeductible")
                     else was == is_ and period_old.get(client) == period_new.get(client)):
            carry("review", d, doc_id=doc, decision=d["decision"], decided_at=d.get("ts"),
                  **{k: d[k] for k in ("art19", "problems") if d.get(k) is not None})
            n += 1
    if n or n_fields:
        oplog("review_carried_over", run_id=run_id, from_run=prev, n=n, n_fields=n_fields)
    return n


def review_state(run: str) -> tuple[dict[str, dict], list[dict]]:
    """The latest decision per document (an "undo" removes it) and the exports, from runs/<run>/review.jsonl."""
    p = OUT / "runs" / run / "review.jsonl"
    dec: dict[str, dict] = {}
    exports: list[dict] = []
    for line in AuditLog.lines(p) if p.exists() else []:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("event") == "review" and e.get("doc_id"):
            if e.get("decision") == "undo":
                dec.pop(e["doc_id"], None)
            else:
                dec[e["doc_id"]] = {k: e.get(k) for k in ("decision", "user", "note", "ts", "art19", "problems")}
        elif e.get("event") == "export":
            exports.append({k: e.get(k) for k in ("user", "ts", "counts")})
    return dec, exports


def review_entries(run: str, log: str = "review.jsonl") -> list[dict]:
    p = OUT / "runs" / run / log
    out = []
    for line in AuditLog.lines(p) if p.exists() else []:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def overrides_of(run: str) -> dict[str, dict]:
    """Documents whose agent fixes a person rejected on this run (ledger_room/agent.py overrides_state)."""
    return agentlib.overrides_state(review_entries(run))


def base_result(result: dict, run: str) -> dict:
    """result.json with the agent fixes a person rejected taken out again (before any field correction)."""
    return agentlib.apply_overrides(result, overrides_of(run))


def corrections_of(run: str) -> dict[str, dict[str, dict]]:
    """Field corrections made by reviewers on this run (corrections.py), from its review log."""
    return corrections.read_state(OUT / "runs" / run / "review.jsonl")


_EFF: dict[str, tuple] = {}   # run -> ((review log size, mtime, result summary), corrected result)


def effective_result(result: dict, run: str) -> dict:
    """The corrected result (corrected_result), compared with what has been exported for other periods since the check."""
    return period_check.with_exports(corrected_result(result, run))


def corrected_result(result: dict, run: str) -> dict:
    """result.json with the reviewers' field corrections applied and the rules checked again (corrections.apply).
    The last answer per run is kept until the review log changes (a check of the rules takes a few tenths of a second)."""
    lp = OUT / "runs" / run / "review.jsonl"
    try:
        st = lp.stat()
        sig = (st.st_size, st.st_mtime_ns, json.dumps(result.get("summary"), sort_keys=True, default=str)[:2000])
    except OSError:
        return result
    hit = _EFF.get(run)
    if hit and hit[0] == sig:
        return hit[1]
    out = corrections.apply(base_result(result, run), corrections_of(run))
    _EFF[run] = (sig, out)
    return out


def standing_decisions(result: dict, run: str) -> dict[str, dict]:
    """review_state's decisions without the "file it" ones that do not hold (any more): the voucher misses something, another
    period's export has claimed it since, or it has a problem now that was not there when the person decided."""
    missing = missing_of(result)
    late = {e["doc_id"]: e["exported_at"] for e in result.get("exceptions", []) if e.get("exported_at")}

    def holds(doc: str, v: dict) -> bool:
        if doc in missing or (v["ts"] or "") < late.get(doc, ""):
            return False
        return v["problems"] is None or set(export.problems(result, doc)) <= set(v["problems"])     # None: an older log
    return {k: v for k, v in review_state(run)[0].items() if v["decision"] not in ("confirm", "nondeductible") or holds(k, v)}


def review_of(result: dict, run: str) -> dict[str, dict]:
    """The standing decisions as the export takes them (export.apply_review)."""
    return {k: {"decision": v["decision"], "user": v["user"], "note": v.get("note") or "", "art19": v.get("art19")}
            for k, v in standing_decisions(result, run).items()}


def missing_of(result: dict) -> dict[str, list[str]]:
    """{doc_id: fields still needed before it can be filed} (export.missing_fields); a result without fields has none."""
    try:
        return export.missing_fields(result)
    except (KeyError, TypeError, ValueError):
        return {}


class H(BaseHTTPRequestHandler):
    timeout = 30        # a client that stops sending cannot hold a thread forever

    def log_message(self, *a):
        pass

    # ---- responses ----
    def _headers(self, ctype: str, n: int, code: int = 200, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(n))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; "
                                                    "style-src 'self' 'unsafe-inline'; connect-src 'self'")
        for k, v in (extra or {}).items():
            self.send_header(k, _hval(v))
        self.end_headers()

    def _json(self, obj, code=200, extra: dict | None = None):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._headers("application/json; charset=utf-8", len(b), code, extra)
        self.wfile.write(b)

    def _file(self, p: Path, base: Path, download: str | None = None):
        p = self._inside(p, base)
        if p is None:
            return self._json({"error": "not found"}, 404)
        b = p.read_bytes()
        extra = {"Content-Disposition": attachment(download)} if download else None
        self._headers(mimetypes.guess_type(p.name)[0] or "application/octet-stream", len(b), 200, extra)
        self.wfile.write(b)

    # ---- sessions ----
    def _ip(self) -> str:
        return self.client_address[0]

    def _session(self) -> dict | None:
        if CFG["local"]:
            return {"user": "local", "role": "admin"}
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "lr_session":
                s = SESSIONS.get(v)
                if s and s["exp"] > time.time():
                    s["token"] = v
                    return s
                SESSIONS.pop(v, None)
        return None

    def _unmasked(self, s: dict, run: str) -> bool:
        exp = UNMASK.get((s["user"], s.get("token", "local"), run))
        return bool(exp and exp > time.time() and privacy.can_unmask(s.get("role")))

    @staticmethod
    def _inside(p: Path, base: Path) -> Path | None:
        if not lexically_inside(p, base):     # before any filesystem call
            return None
        try:
            p = p.resolve()
            p.relative_to(base.resolve())
        except Exception:
            return None
        return p if p.is_file() else None

    def _host_ok(self) -> bool:
        """Local mode trusts every request, so it must come to this machine by a loopback name (DNS rebinding)."""
        if not CFG["local"]:
            return True
        port = CFG["port"]
        host = (self.headers.get("Host") or "").strip().lower()
        if host and host in CFG.get("proxy_hosts", ()):
            return True     # --proxy-origin / --proxy-host: an authenticating reverse proxy on this machine
        return host in {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is not None:
            scheme = "https" if CFG["tls"] or CFG["secure"] else "http"
            if origin != f"{scheme}://{self.headers.get('Host') or ''}" and origin != CFG.get("proxy_origin"):
                return False
        site = self.headers.get("Sec-Fetch-Site")
        return site is None or site in ("same-origin", "none")

    def _gate(self, path: str):
        """None when allowed; otherwise an error response has been sent."""
        if path in PUBLIC or path.startswith("/static/"):
            return None, None
        s = self._session()
        if s is None:
            self._json({"error": "login required"}, 401)
            return False, None
        if path in ADMIN_ONLY and s["role"] != "admin":
            oplog("denied", user=s["user"], path=path, ip=self._ip())
            self._json({"error": "admin only"}, 403)
            return False, s
        return None, s

    def _body(self) -> dict | None:
        """The JSON object sent, or None after an error response (bad length, too long, not a JSON object)."""
        raw = (self.headers.get("Content-Length") or "0").strip()
        if not raw.isdigit():
            self.close_connection = True
            self._json({"error": "bad Content-Length"}, 400)
            return None
        n = int(raw)
        if n > MAX_BODY:
            self.close_connection = True
            self._json({"error": "request too large"}, 413)
            return None
        try:
            b = json.loads(self.rfile.read(n) or b"{}") if n else {}
        except ValueError:
            b = None
        if not isinstance(b, dict):
            self._json({"error": "send a JSON object"}, 400)
            return None
        return b

    def do_GET(self):
        self._or_disk_error(self._get)

    def do_POST(self):
        self._or_disk_error(self._post)

    def _or_disk_error(self, handle) -> None:
        """Nothing is answered before its log entry is written, so a log that cannot be written can still be said."""
        try:
            handle()
        except pipeline.DiskError as e:
            self._json({"error": e.zh, "error_en": e.en, "code": e.code}, 503)

    def _get(self):
        if not self._host_ok():
            return self._json({"error": "unexpected Host header"}, 403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = unquote(u.path)
        bad, s = self._gate(path)
        if bad is False:
            return
        for pre in ("/static/", "/img/", "/out/"):
            if path.startswith(pre) and not safe_subpath(path[len(pre):]):
                return self._json({"error": "not found"}, 404)
        if path in ("/api/result", "/api/export", "/api/audit-log", "/api/review", "/api/export-summary", "/api/boxes") \
                and not valid_run(q.get("run", "")):
            return self._json({"error": "bad run"}, 400)
        if CFG["booth"] and (path in ("/api/export", "/api/export-summary")       # these two write a log or a file
                             or path.startswith("/img/") and not path.startswith(f"/img/{BOOTH_SET}/")):
            return self._json(BOOTH_REFUSAL, 403)
        if path in ("/", "/index.html"):
            return self._file(STATIC / "index.html", STATIC)
        if path == "/favicon.ico":      # browsers ask for it at the root whatever the page links
            return self._file(STATIC / "brand" / "ledger-room.ico", STATIC)
        if path.startswith("/static/"):
            return self._file(STATIC / path[len("/static/"):], STATIC)
        if path == "/api/me":
            me = self._session()
            tz = server_utc_offset_s()   # run ids carry the server's local time; the page needs this to show "x min ago"
            return self._json({"user": me["user"], "role": me["role"], "local": CFG["local"], "tz_offset_s": tz,
                               "can_unmask": privacy.can_unmask(me["role"]), "booth": CFG["booth"],
                               "open_folder": can_open_folder()} if me else
                              {"user": None, "local": CFG["local"], "tz_offset_s": tz})
        if path.startswith("/img/"):    # receipt images only: not clients.json, not data/out (results, logs, cache)
            p = self._picture(path[len("/img/"):])
            return self._file(p, DATA) if p else self._json({"error": "not found"}, 404)
        if path.startswith("/out/"):    # evidence crops only; results, exports and logs go through the API below
            p = OUT / path[len("/out/"):]
            if p.suffix.lower() not in IMG_EXT or p.parent.name != "crops":
                return self._json({"error": "not found"}, 404)
            return self._file(p, OUT)
        if path == "/api/inboxes":
            return self._json(inboxes())
        if path == "/api/inbox":
            st = q.get("set", "main")
            if st not in {i["set"] for i in inboxes()}:
                return self._json({"error": "unknown inbox"}, 400)
            _, clients, docs = open_inbox(st)
            unread = pipeline.unread_files(st)
            box = next(i for i in inboxes() if i["set"] == st)
            return self._json({"set": st, "name": box["name"], "synthetic": box["synthetic"], "problems": box["problems"],
                               "skipped": [u["file"] for u in unread], "unread": unread,
                               "clients": [privacy.mask_client(c) for c in clients.values()],
                               "docs": [{k: v for k, v in d.items() if k not in ("path", "source")} | {"image": f"{st}/clients/{d['doc_id']}"}
                                        for d in docs]})
        if path == "/api/runs":
            rd = OUT / "runs"
            runs = sorted([p.name for p in rd.iterdir() if (p / "result.json").exists()], reverse=True) if rd.exists() else []
            return self._json(runs)
        if path == "/api/result":
            run = q.get("run", "")
            clear = q.get("unmask") == "1" and self._unmasked(s, run)
            oplog("view_result", user=s["user"], run_id=run, ip=self._ip(), masked=not clear)
            p = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
            if p is None:
                return self._json({"error": "not found"}, 404)
            res = effective_result(json.loads(p.read_text(encoding="utf-8")), run)
            return self._json(res if clear else privacy.mask_result(res))
        if path == "/api/review":
            run = q.get("run", "")
            rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
            if rp is None:
                return self._json({"error": "not found"}, 404)
            result = effective_result(json.loads(rp.read_text(encoding="utf-8")), run)
            exports = review_state(run)[1]
            try:
                status = {r["doc_id"]: r["status"] for r in export.reviewed_rows(result, {})}
            except (KeyError, TypeError, ValueError):
                status = {}
            missing = missing_of(result)
            dec = standing_decisions(result, run)
            if not (q.get("unmask") == "1" and self._unmasked(s, run)):
                names = privacy.personal_names(result) if "docs" in result else ()
                dec = {k: privacy.mask_entries([v], names)[0] for k, v in dec.items()}
            lp = OUT / "runs" / run / "review.jsonl"
            v = AuditLog.verify_detail(lp, keys.audit_key(create=False), head=True) if lp.exists() else None
            return self._json({"decisions": dec, "exports": exports, "status": status, "missing": missing,
                               "corrections": corrections_of(run), "agent_overrides": overrides_of(run),
                               "blocking": sorted(export.BLOCKING),
                               "log_ok": None if v is None else bool(v["chain_ok"] and v["mac_ok"] is not False
                                                                      and v.get("tail_ok") is not False)})
        if path == "/api/boxes":
            return self._boxes(q.get("run", ""), q.get("doc", ""))
        if path == "/api/export-summary":
            run = q.get("run", "")
            rdir = OUT / "runs" / run
            rp = self._inside(rdir / "result.json", OUT / "runs")
            if rp is None:
                return self._json({"error": "not found"}, 404)
            oplog("export_summary_csv", user=s["user"], run_id=run, ip=self._ip())
            if corrections_of(run) or overrides_of(run) or review_state(run)[0]:    # what people did changes the totals
                result = effective_result(json.loads(rp.read_text(encoding="utf-8")), run)
                tmp = rdir / f"export_summary.{threading.get_ident()}.tmp"
                export.write_summary_csv(result, tmp, review_of(result, run))
                b = tmp.read_bytes()
                tmp.unlink(missing_ok=True)
                self._headers("text/csv; charset=utf-8", len(b), 200,
                              {"Content-Disposition": attachment(f"ledger_room_{run}_401_summary.csv")})
                self.wfile.write(b)
                return
            if not (rdir / "export_summary.csv").exists():
                export.write_summary_csv(json.loads(rp.read_text(encoding="utf-8")), rdir / "export_summary.csv")
            return self._file(rdir / "export_summary.csv", OUT / "runs", download=f"ledger_room_{run}_401_summary.csv")
        if path == "/api/jobs":
            st = q.get("set", "")
            if st not in {i["set"] for i in inboxes()}:
                return self._json({"error": "unknown inbox"}, 400)
            jid = ACTIVE.get(st)
            j = JOBS.get(jid) if jid else None
            return self._json({"active": public_job(j) if j and j.get("status") in RUNNING else None,
                               "interrupted": interrupted_runs(st)})
        if path == "/api/export":
            run = q.get("run", "")
            clear = q.get("unmask") == "1" and self._unmasked(s, run)
            fmt = q.get("format") if q.get("format") in ("xlsx", "both") else "csv"
            oplog("export_media_csv", user=s["user"], run_id=run, ip=self._ip(), masked=not clear, format=fmt)
            rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
            result = json.loads(rp.read_text(encoding="utf-8")) if rp is not None else {}
            if "docs" in result and "clients" in result:
                result = effective_result(result, run)     # the reviewers' field corrections, rules checked again
                # the reviewers' decisions (review.jsonl) applied; the export itself goes into that log too
                review = review_of(result, run)
                text = export.reviewed_csv_text(result, review)
                counts: dict[str, int] = {}
                for r in export.reviewed_rows(result, review):
                    counts[r["status"]] = counts.get(r["status"], 0) + 1
                review_log(run).add("export", user=s["user"], counts=counts, reviewed=len(review), masked=not clear,
                                    corrected_fields=result.get("summary", {}).get("n_corrected_fields", 0),
                                    # what the next period is compared with (period_check.load_exported)
                                    set=result.get("summary", {}).get("set") or run,
                                    filed=period_check.export_record(result, review))
                if not clear:
                    text = privacy.mask_csv(text, privacy.personal_names(result))
                name = f"ledger_room_{run}_media_reviewed{'' if clear else '_masked'}"
                csv_name, xlsx_name = name + ".csv", name + ".xlsx"
                if fmt != "csv" and q.get("lang") == "en":       # in English: the CSV's own columns
                    book = voucher_export.csv_as_xlsx(text)
                elif fmt != "csv":
                    book = filing_sheet.xlsx(result, export.reviewed_rows(result, review), None if clear else privacy.personal_names(result))
                    xlsx_name = sheet_name(run, result)
                if fmt == "both":       # the page saves one and shows the lines of the other: one export, one entry on record
                    return self._json({"csv": {"name": csv_name, "csv": text},
                                       "xlsx": {"name": xlsx_name, "b64": base64.b64encode(book).decode("ascii")}})
                b, name = (book, xlsx_name) if fmt == "xlsx" else (text.encode("utf-8"), csv_name)
                ctype = voucher_export.XLSX_TYPE if fmt == "xlsx" else "text/csv; charset=utf-8"
                self._headers(ctype, len(b), 200, {"Content-Disposition": attachment(name)})
                self.wfile.write(b)
                return
            name = f"ledger_room_{run}_media{'' if clear else '_masked'}.csv"
            rdir = OUT / "runs" / run
            if (valid_run(run) and lexically_inside(rdir, OUT / "runs") and (rdir / "result.json").is_file()
                    and not (rdir / "export_media.csv").exists()):
                # runs from before the CSV was written at the end of each run: build it from the stored result
                export.write_csv(json.loads((rdir / "result.json").read_text(encoding="utf-8")), rdir / "export_media.csv")
            p = self._inside(OUT / "runs" / run / "export_media.csv", OUT / "runs")
            if p is None or clear:
                return self._file(OUT / "runs" / run / "export_media.csv", OUT / "runs", download=name)
            rp = p.parent / "result.json"
            if not rp.is_file():     # without the result we do not know which names to mask
                return self._json({"error": "not found"}, 404)
            names = privacy.personal_names(json.loads(rp.read_text(encoding="utf-8")))
            b = privacy.mask_csv(p.read_text(encoding="utf-8"), names).encode("utf-8")
            self._headers("text/csv; charset=utf-8", len(b), 200, {"Content-Disposition": attachment(name)})
            self.wfile.write(b)
            return
        if path in ("/api/audit-log", "/api/oplog"):
            if path == "/api/oplog":
                p = OUT / "oplog.jsonl"
            else:
                p = OUT / "runs" / q.get("run", "") / "audit_log.jsonl"
                if not lexically_inside(p, OUT / "runs"):
                    return self._json({"error": "bad run"}, 400)
            if not p.exists():
                return self._json({"error": "not found"}, 404)
            oplog("view_" + path.rsplit("/", 1)[-1].replace("-", "_"), user=s["user"], run_id=q.get("run"), ip=self._ip())
            v = AuditLog.verify_detail(p, keys.audit_key(create=False), head=True)
            entries = []
            for x in AuditLog.lines(p):
                try:
                    entries.append(json.loads(x))
                except ValueError:
                    entries.append({"event": "unreadable_line"})
            if not (q.get("unmask") == "1" and self._unmasked(s, q.get("run") or "oplog")):
                entries = privacy.mask_entries(entries)
            return self._json({"verified": v["chain_ok"] and v["mac_ok"] is not False and v.get("tail_ok") is not False
                               and not v.get("unsigned"),
                               "chain_ok": v["chain_ok"], "mac_ok": v["mac_ok"], "tail_ok": v.get("tail_ok"),
                               "unsigned": bool(v.get("unsigned")),
                               "entries_verified": v["n"], "entries": entries[-500:]})
        if path.startswith("/api/job/"):
            j = JOBS.get(path.rsplit("/", 1)[-1])
            return self._json(public_job(j) if j else {"error": "no such job"}, 200 if j else 404)
        if path == "/api/status":
            return self._json({"model_loaded": _reader is not None, "model_state": model_status(),
                               "model": _reader.model_id if _reader else None,
                               "device": _reader.device if _reader else None,
                               "hardware": hardware_name(),
                               "strict": pipeline.STRICT,
                               "agent": agent_status()})
        return self._json({"error": "not found"}, 404)

    def _login(self, b: dict):
        name, pw = str(b.get("user", ""))[:64], str(b.get("password", ""))[:256]
        if CFG["local"]:
            return self._json({"user": "local", "role": "admin", "local": True})
        ip, now = self._ip(), time.time()
        with FAILS_LOCK:        # reserve the attempt before the slow password check, so parallel guesses count too
            f, g = FAILS.setdefault(name, [0, 0]), IP_FAILS.setdefault(ip, [0, 0])
            locked = f[1] > now or g[1] > now or f[0] >= MAX_FAILS or g[0] >= MAX_IP_FAILS
            if not locked:
                f[0] += 1
                g[0] += 1
        if locked:
            oplog("login_locked", user=name, ip=ip)
            return self._json({"error": "too many attempts; try again in a few minutes"}, 429)
        role = userdb.check(CFG["users"], name, pw)
        with FAILS_LOCK:
            if role is None:
                for d, k, cap in ((FAILS, name, MAX_FAILS), (IP_FAILS, ip, MAX_IP_FAILS)):
                    e = d.setdefault(k, [0, 0])
                    if e[0] >= cap:
                        d[k] = [0, time.time() + LOCK_S]
            else:
                FAILS.pop(name, None)
                g = IP_FAILS.get(ip)
                if g:
                    g[0] = max(0, g[0] - 1)
        if role is None:
            oplog("login_failed", user=name, ip=ip)
            return self._json({"error": "wrong user name or password"}, 401)
        tok = secrets.token_urlsafe(32)
        SESSIONS[tok] = {"user": name, "role": role, "exp": time.time() + SESSION_S}
        oplog("login", user=name, role=role, ip=ip)
        secure = "; Secure" if CFG["tls"] or CFG["secure"] else ""
        return self._json({"user": name, "role": role, "local": False},
                          extra={"Set-Cookie": f"lr_session={tok}; HttpOnly; SameSite=Strict; Path=/; "
                                               f"Max-Age={SESSION_S}{secure}"})

    @staticmethod
    def _picture(image: str) -> Path | None:
        """The picture of one document (upright, at most intake.MAX_SIDE): the one the reader saw, never the PDF or
        phone original itself. None when there is none to show."""
        p = DATA / image
        src = intake.split_page(p)[0]
        if src.suffix.lower() not in intake.TYPES or H._inside(src, DATA) is None or H._inside(src, OUT) is not None:
            return None
        try:
            return intake.picture(p, DATA, OUT)
        except (intake.Unreadable, OSError):
            return None

    def _boxes(self, run: str, doc: str):
        """Field boxes around the value only, turned with the paper (ledger_room/tight_boxes.py), for one document.
        Drawing only; kept in runs/<run>/field_boxes.json so each is worked out once."""
        rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
        if rp is None:
            return self._json({"error": "not found"}, 404)
        res = effective_result(json.loads(rp.read_text(encoding="utf-8")), run)
        d = next((x for x in res.get("docs", []) if x.get("doc_id") == doc), None)
        img = self._picture(d["image"]) if d and d.get("image") else None
        if img is None:
            return self._json({"error": "not found"}, 404)
        from ledger_room import tight_boxes
        with BOX_LOCK:
            data = BOX_CACHE.get(run)
            if data is None:
                data = BOX_CACHE[run] = tight_boxes.load_cache(OUT / "runs" / run)
            cache = data["docs"].setdefault(doc, {})
            n0 = len(cache)
        try:
            boxes = tight_boxes.for_doc(img, d, cache)
        except Exception as e:      # drawing only: the page keeps the reader's boxes
            return self._json({"boxes": {}, "error": f"{type(e).__name__}"})
        if len(cache) != n0 and not CFG["booth"]:
            with BOX_LOCK:
                tight_boxes.save_cache(OUT / "runs" / run, data)
        return self._json({"boxes": boxes, "image_size": d.get("image_size")})

    def _correct(self, body: dict, s: dict):
        """A reviewer corrects one field the reader got wrong: {run, doc_id, field, value, note?} or {..., revert: true}.
        Logged in the run's review log (hash chain + HMAC, like the decisions) and the operation log; the machine
        reading stays in result.json. Answers with the corrected document and its exceptions after the rules ran again."""
        run, doc, field = str(body.get("run", "")), str(body.get("doc_id", ""))[:200], str(body.get("field", ""))
        note = str(body.get("note", "")).strip()[:300]
        if not valid_run(run):
            return self._json({"error": "bad run"}, 400)
        rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
        if rp is None:
            return self._json({"error": "unknown run"}, 400)
        stored = json.loads(rp.read_text(encoding="utf-8"))
        result = base_result(stored, run)
        d0 = next((d for d in result.get("docs", []) if d.get("doc_id") == doc), None)
        if d0 is None or not isinstance(d0.get("fields"), dict):
            return self._json({"error": "unknown document"}, 400)
        if field not in corrections.EDITABLE:
            return self._json({"error": "this field cannot be corrected", "code": "field"}, 400)
        old = corrections.reading(d0, field)
        kind = corrections.reading(next(d for d in corrected_result(stored, run)["docs"] if d["doc_id"] == doc), "doc_type")
        try:
            new = old if body.get("revert") is True else corrections.normalize(field, body.get("value"), kind)
        except corrections.Invalid as e:
            return self._json({"error": str(e), "code": e.code}, 400)
        with REVIEW_LOCK:       # one correction at a time per server: "previous" must be the value shown before it
            cur = corrections_of(run).get(doc, {}).get(field)
            previous = cur["new"] if cur else old
            changed = new != previous
        ag = d0.get("agent") or {}
        over_agent = (field in (ag.get("accepted") or {}) and ag.get("status") == "verified"
                      and not ag.get("overridden"))
        if changed:
            # a person changing a value the agent put in overrides the agent: the entry says so
            review_log(run).add("correct", doc_id=doc, field=field, old=old, new=new, previous=previous, note=note,
                                user=s["user"], role=s["role"],
                                **({"over_agent": True, "machine": (ag.get("machine") or {}).get(field)}
                                   if over_agent else {}))
            oplog("correct", user=s["user"], run_id=run, doc_id=doc, field=field, old=previous, new=new, ip=self._ip())
        eff = effective_result(stored, run)
        d = next(x for x in eff["docs"] if x["doc_id"] == doc)
        exs = [e for e in eff["exceptions"] if e.get("doc_id") == doc]
        try:
            status = next((r["status"] for r in export.rows(eff) if r["doc_id"] == doc), None)
        except (KeyError, TypeError, ValueError):
            status = None
        out = {"ok": True, "changed": changed, "doc_id": doc, "field": field, "value": corrections.reading(d, field),
               "machine": old, "corrections": d.get("corrections") or {}, "exceptions": exs, "status": status,
               "missing": missing_of(eff).get(doc, [])}
        if not self._unmasked(s, run):
            names = privacy.personal_names(result)
            out["exceptions"] = privacy.mask_entries(exs, names)
        return self._json(out)

    def _agent_override(self, body: dict, s: dict):
        """A person does not accept the agent's fixes on one document ({run, doc_id, action: "reject", note?}), or
        takes that back ("restore"). Logged in the run's review log (hash chain + HMAC) and the operation log. A rejected
        document is back to its first reading and its original reasons: it waits for a person again."""
        run, doc = str(body.get("run", "")), str(body.get("doc_id", ""))[:200]
        action, note = str(body.get("action", "")), str(body.get("note", "")).strip()[:300]
        if not valid_run(run):
            return self._json({"error": "bad run"}, 400)
        rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
        if rp is None:
            return self._json({"error": "unknown run"}, 400)
        if action not in ("reject", "restore"):
            return self._json({"error": "action must be reject or restore"}, 400)
        stored = json.loads(rp.read_text(encoding="utf-8"))
        d0 = next((d for d in stored.get("docs", []) if d.get("doc_id") == doc), None)
        if d0 is None or (d0.get("agent") or {}).get("status") != "verified":
            return self._json({"error": "no agent fix on this document", "code": "no_agent"}, 400)
        with OVERRIDE_LOCK:     # one at a time: "changed" must compare with the state just before this entry
            now = doc in overrides_of(run)
            changed = now != (action == "reject")
            if changed:
                review_log(run).add("agent_override", doc_id=doc, action=action, note=note, user=s["user"],
                                    role=s["role"], accepted=d0["agent"].get("accepted"),
                                    machine=d0["agent"].get("machine"))
        if changed:
            oplog("agent_override", user=s["user"], run_id=run, doc_id=doc, action=action, ip=self._ip())
        eff = effective_result(stored, run)
        exs = [e for e in eff["exceptions"] if e.get("doc_id") == doc]
        if not self._unmasked(s, run):
            exs = privacy.mask_entries(exs, privacy.personal_names(stored))
        return self._json({"ok": True, "changed": changed, "doc_id": doc, "action": action, "exceptions": exs})

    def _demo_export(self, body: dict, s: dict):
        """Demo mode, synthetic sample inboxes only: the export a set of decisions made in the browser would give,
        {run, decisions: {doc_id: decision}}. Writes nothing: no review log entry, no operation log entry, no file.
        Personal data is always masked. The real export (GET /api/export) is the only one that goes on record."""
        run = str(body.get("run", ""))
        if not valid_run(run):
            return self._json({"error": "bad run"}, 400)
        rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
        if rp is None:
            return self._json({"error": "unknown run"}, 400)
        stored = json.loads(rp.read_text(encoding="utf-8"))
        if not run_is_synthetic(run, stored):
            return self._json({"error": "demo mode is for the synthetic sample inboxes only", "code": "not_synthetic"}, 403)
        if "docs" not in stored or "clients" not in stored:
            return self._json({"error": "this run has no documents to export"}, 400)
        raw = body.get("decisions") or {}
        if not isinstance(raw, dict):
            return self._json({"error": "decisions must be an object"}, 400)
        known = ({d.get("doc_id") for d in stored.get("docs", [])}
                 | {e.get("doc_id") for e in (stored.get("period_check") or {}).get("exceptions", [])})
        review = {}
        for doc, dec in raw.items():        # {"decision", "art19"}, as POST /api/review takes them
            dec = dec if isinstance(dec, dict) else {"decision": dec}
            if doc not in known or dec.get("decision") not in export.DECISIONS:
                return self._json({"error": "unknown document or decision", "doc_id": str(doc)[:200]}, 400)
            review[doc] = {"decision": dec["decision"], "art19": dec.get("art19") is True, "user": "demo",
                           "note": "demo mode, not logged"}
        result = effective_result(stored, run)
        names = privacy.personal_names(result)
        media = privacy.mask_csv(export.reviewed_csv_text(result, review), names)
        counts: dict[str, int] = {}
        for r in export.reviewed_rows(result, review):
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        import csv
        import io
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=export.SUMMARY_COLUMNS, lineterminator="\r\n")
        w.writeheader()
        w.writerows(export.period_summary(result, review))
        summary = privacy.mask_csv("﻿" + buf.getvalue(), names)
        en = body.get("lang") == "en"
        book = voucher_export.csv_as_xlsx(media) if en else filing_sheet.xlsx(result, export.reviewed_rows(result, review), names)
        return self._json({"demo": True, "logged": False, "counts": counts, "reviewed": len(review),
                           "xlsx": {"name": f"ledger_room_{run}_DEMO.xlsx" if en else sheet_name(run, result, demo=True),
                                    "b64": base64.b64encode(book).decode("ascii")},
                           "media": {"name": f"ledger_room_{run}_media_reviewed_masked_DEMO.csv", "csv": media},
                           "summary": {"name": f"ledger_room_{run}_401_summary_DEMO.csv", "csv": summary}})

    def _drain(self) -> None:
        """Read and drop a refused request's body (closing with unread data makes Windows reset the connection
        before the client sees the error)."""
        raw = (self.headers.get("Content-Length") or "0").strip()
        if raw.isdigit() and int(raw) <= MAX_BODY:
            self.rfile.read(int(raw))
        else:
            self.close_connection = True

    def _post(self):
        if not self._host_ok():
            self._drain()
            return self._json({"error": "unexpected Host header"}, 403)
        u = urlparse(self.path)
        path = u.path
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":     # a cross-site form or no-cors fetch cannot send this without a preflight
            self._drain()
            return self._json({"error": "send application/json"}, 415)
        if not self._same_origin():
            self._drain()
            return self._json({"error": "cross-origin request refused"}, 403)
        body = self._body()
        if body is None:
            return
        if CFG["booth"] and path != "/api/demo-export":     # the one POST that writes nothing
            return self._json(BOOTH_REFUSAL, 403)
        if path == "/api/login":
            return self._login(body)
        if path == "/api/logout":
            s = self._session()
            if s and s.get("token"):
                SESSIONS.pop(s["token"], None)
                oplog("logout", user=s["user"], ip=self._ip())
            return self._json({"ok": True}, extra={"Set-Cookie": "lr_session=; Max-Age=0; Path=/"})
        bad, s = self._gate(path)
        if bad is False:
            return
        if path == "/api/unmask":
            run, reason = str(body.get("run", "")), str(body.get("reason", "")).strip()[:300]
            if not valid_run(run, allow_oplog=True):
                return self._json({"error": "bad run"}, 400)
            if not privacy.can_unmask(s["role"]):
                oplog("denied", user=s["user"], path="/api/unmask", run_id=run, ip=self._ip())
                return self._json({"error": "your role cannot unmask personal data"}, 403)
            if run != "oplog" and self._inside(OUT / "runs" / run / "result.json", OUT / "runs") is None:
                return self._json({"error": "unknown run"}, 400)
            if len(reason) < 4:
                return self._json({"error": "give a reason (it goes to the operation log)"}, 400)
            now = time.time()
            for k in [k for k, exp in list(UNMASK.items()) if exp <= now]:    # drop expired grants
                UNMASK.pop(k, None)
            UNMASK[(s["user"], s.get("token", "local"), run)] = now + UNMASK_S
            oplog("unmask", user=s["user"], role=s["role"], run_id=run, reason=reason, seconds=UNMASK_S, ip=self._ip())
            return self._json({"ok": True, "run": run, "expires_s": UNMASK_S})
        if path == "/api/review":
            run, doc = str(body.get("run", "")), str(body.get("doc_id", ""))[:200]
            decision, note = str(body.get("decision", "")), str(body.get("note", "")).strip()[:300]
            if not valid_run(run):
                return self._json({"error": "bad run"}, 400)
            rp = self._inside(OUT / "runs" / run / "result.json", OUT / "runs")
            if rp is None:
                return self._json({"error": "unknown run"}, 400)
            if decision not in export.DECISIONS + ("undo",):
                return self._json({"error": "decision must be one of " + ", ".join(export.DECISIONS + ("undo",))}, 400)
            result = json.loads(rp.read_text(encoding="utf-8"))
            known = ({d.get("doc_id") for d in result.get("docs", [])}
                     | {e.get("doc_id") for e in (result.get("period_check") or {}).get("exceptions", [])})
            if doc not in known:
                return self._json({"error": "unknown document"}, 400)
            said = {}
            if decision in ("confirm", "nondeductible"):
                now = effective_result(result, run)
                missing = missing_of(now).get(doc)
                if missing:
                    return self._json({"error": "still missing: " + ", ".join(missing), "missing": missing,
                                       "code": "zero_tax" if missing == ["tax_type"] else "missing_fields"}, 409)
                if "docs" in now:
                    said["problems"] = export.problems(now, doc)
                if decision == "confirm" and any(e["doc_id"] == doc and e["rule_id"] == "S19_NONDEDUCTIBLE" for e in
                                                 now.get("exceptions", []) + (now.get("period_check") or {}).get("exceptions", [])):
                    # claiming this tax is a statement about what the purchase was for: only on the person's own word
                    if body.get("art19") is not True:
                        return self._json({"error": "say that it was for the business or for resale (art19: true), or choose "
                                                    "nondeductible", "code": "art19"}, 409)
                    said["art19"] = True
            review_log(run).add("review", doc_id=doc, decision=decision, note=note, user=s["user"], role=s["role"], **said)
            oplog("review", user=s["user"], run_id=run, doc_id=doc, decision=decision, ip=self._ip())
            return self._json({"ok": True, "doc_id": doc, "decision": decision, "user": s["user"]})
        if path == "/api/demo-export":
            return self._demo_export(body, s)
        if path == "/api/open-folder":
            st = str(body.get("set", ""))
            if not can_open_folder() or st not in {i["set"] for i in inboxes()}:
                return self._json({"error": "not allowed here"}, 403)
            try:
                (DATA / st / "clients").mkdir(exist_ok=True)
                os.startfile(DATA / st / "clients")
            except OSError as e:
                return self._json({"error": f"資料夾打不開：{e}", "error_en": f"The folder could not be opened: {e}"}, 500)
            return self._json({"ok": True})
        if path == "/api/correct":
            return self._correct(body, s)
        if path == "/api/agent-override":
            return self._agent_override(body, s)
        if path == "/api/run":
            st = str(body.get("set", "main"))[:64]
            resume = str(body.get("resume") or "")
            reread = body.get("reread") or None          # true: read every voucher again; a doc_id: that one
            live = bool(body.get("live")) or bool(resume) or bool(reread)
            box = next((i for i in inboxes() if i["set"] == st), None)
            if box is None:
                return self._json({"error": "unknown inbox"}, 400)
            if live and s["role"] != "admin":
                oplog("denied", user=s["user"], path="/api/run live", ip=self._ip())
                return self._json({"error": "only an admin can run the model live"}, 403)
            if box["problems"]:
                return self._json({"error": "\n".join(p["zh"] for p in box["problems"]), "code": "inbox",
                                   "error_en": "\n".join(p["en"] for p in box["problems"]), "problems": box["problems"]}, 400)
            if reread is not None and reread is not True and reread not in [d["doc_id"] for d in open_inbox(st)[2]]:
                return self._json({"error": "unknown document"}, 400)
            reuse = None
            if resume:
                old = next((r for r in interrupted_runs(st) if r["run_id"] == resume), None) if valid_run(resume) else None
                reread = old["reread"] if old else None
                try:
                    reuse = set(json.loads((OUT / "runs" / resume / "job.json").read_text(encoding="utf-8"))["done"]) \
                        if old else None
                except (OSError, ValueError, KeyError, TypeError):
                    reuse = None
                if reuse is None:
                    return self._json({"error": "nothing to resume for that run"}, 400)
            with RUN_LOCK:      # one check at a time per inbox: a second press (or a second tab) joins the first
                cur = JOBS.get(ACTIVE.get(st) or "")
                if cur and cur.get("status") in RUNNING:
                    return self._json({"error": "this inbox is already being checked", "job": public_job(cur)}, 409)
                jid = uuid.uuid4().hex[:10]
                run_id = f"{st}-{time.strftime('%Y%m%d-%H%M%S')}-{jid[:4]}-{'live' if live else 'replay'}"
                JOBS[jid] = {"id": jid, "set": st, "live": live, "status": "queued", "i": 0, "n": 0, "run_id": run_id,
                             "user": s["user"], "started": time.time(), "_done": [], "reread": reread,
                             **({"resumed_from": resume, "n_reused": len(reuse)} if resume else {})}
                ACTIVE[st] = jid
            if resume:      # the old folder says where its documents went
                op = OUT / "runs" / resume / "job.json"
                try:
                    oj = json.loads(op.read_text(encoding="utf-8"))
                    op.write_text(json.dumps(oj | {"status": "resumed", "resumed_by": run_id}, ensure_ascii=False),
                                  encoding="utf-8")
                except (OSError, ValueError):
                    pass
            save_job(JOBS[jid])
            oplog("run_start", user=s["user"], inbox=st, live=live, ip=self._ip(), run_id=run_id,
                  **({"resumed_from": resume} if resume else {}), **({"reread": reread} if reread else {}))
            threading.Thread(target=run_job, args=(jid, st, live, s["user"], reuse, resume or None), daemon=True).start()
            return self._json(public_job(JOBS[jid]))
        if path == "/api/stop":
            job = JOBS.get(ACTIVE.get(str(body.get("set", ""))) or "")
            if job is None or job.get("status") not in RUNNING:
                return self._json({"error": "這個收件匣現在沒有在檢查。", "error_en": "No check is running on this inbox.",
                                   "code": "not_running"}, 409)
            if job["live"] and s["role"] != "admin":
                oplog("denied", user=s["user"], path="/api/stop", ip=self._ip())
                return self._json({"error": "only an admin can stop a live check"}, 403)
            job["stopping"] = s["user"]      # seen after the voucher being read, or at once while the model loads
            return self._json(public_job(job))
        return self._json({"error": "not found"}, 404)


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Server(ThreadingHTTPServer):
    """ThreadingHTTPServer that does the TLS handshake in the request thread (a slow client cannot stall accept)."""
    ssl_ctx: ssl.SSLContext | None = None
    request_queue_size = 64                 # the default 5 dropped a thumbnail now and then when a page asks for many
    allow_reuse_address = os.name != "nt"   # on Windows it lets a second copy listen on the same port, unnoticed

    def handle_error(self, request, client_address):
        """A page that was closed or went on before its photo had arrived is no error: no traceback in the black window."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)

    def finish_request(self, request, client_address):
        if self.ssl_ctx is None:
            return super().finish_request(request, client_address)
        request.settimeout(H.timeout)
        try:
            tls = self.ssl_ctx.wrap_socket(request, server_side=True)
        except (ssl.SSLError, OSError):     # plain HTTP, port scans, aborted handshakes: nothing to answer
            return
        with tls:
            super().finish_request(tls, client_address)


def running_ledger_room(tls: bool, host: str, port: int) -> dict | None:
    """What /api/me of the Ledger Room that answers there says (it logs nothing), or None when something else does."""
    c = (http.client.HTTPSConnection(host, port, timeout=5, context=ssl._create_unverified_context()) if tls
         else http.client.HTTPConnection(host, port, timeout=5))
    try:
        c.request("GET", "/api/me")
        me = json.loads(c.getresponse().read())
        return me if "tz_offset_s" in me else None
    except (OSError, http.client.HTTPException, ValueError, TypeError):
        return None
    finally:
        c.close()


def preload() -> None:
    try:
        if get_model.has_model(get_model.find_model_dir()):
            print("模型載入中，第一次通常要一分鐘左右。網頁可以先用。", flush=True)
        get_reader()
        print(f"模型載入好了（{MODEL['took_s']} 秒）。", flush=True)
    except pipeline.UserError as e:
        print(f"{e.zh}\n示範資料和讀過的單據還是可以看。", flush=True)


def check_encryption() -> None:
    enc = privacy.encryption_self_check(DATA, warn=lambda m: None)       # never blocks
    if enc["status"] != "encrypted":
        print(f"提醒：放資料的磁碟（{enc.get('volume')}）沒有 BitLocker 加密，或查不到。程式照常能用；放真公司的資料以前，先把加密打開。",
              flush=True)
    oplog("encryption_check", status=enc["status"], volume=enc.get("volume"), method=enc.get("method"))


def main():
    global OPLOG, OUT
    sys.stdout.reconfigure(errors="replace")        # output redirected to a file may be in a code page without Chinese
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--cert", help="TLS certificate (PEM); serve HTTPS")
    ap.add_argument("--key", help="TLS private key (PEM) for --cert")
    ap.add_argument("--proxy-origin", metavar="URL",
                    help="local mode only: also accept requests forwarded by an authenticating reverse proxy on this "
                         "machine whose browser origin is URL (e.g. JupyterLab's /proxy/8780/ on a remote host)")
    ap.add_argument("--proxy-host", metavar="HOST:PORT",
                    help="with --proxy-origin: the Host header that proxy sends, when it is not the origin's host")
    ap.add_argument("--not-strict", action="store_true",
                    help="accept a value on one source (development only); the app checks strictly by default")
    ap.add_argument("--all-inboxes", action="store_true",
                    help="list every inbox under data/ (development), also private_* and the evaluation sets that are "
                         "left out by default")
    ap.add_argument("--open", action="store_true", help="open the page in the browser (啟動.bat)")
    ap.add_argument("--no-preload", action="store_true",
                    help="do not load the model at start-up; the first check that needs it does (tests)")
    ap.add_argument("--behind-tls-proxy", action="store_true",
                    help="plain HTTP here, but only an HTTPS reverse proxy reaches this port; marks the cookie Secure")
    ap.add_argument("--booth", action="store_true",
                    help="a show table: opens on the guessing game, shows the synthetic sample inbox only, refuses "
                         "every request that writes, and neither reads nor writes data/out")
    a = ap.parse_args()
    # The app always runs strict reading unless told not to (docs/strict.md): a filing value needs two agreeing
    # sources, otherwise a person sees it. LEDGER_STRICT_READ=0 or --not-strict turns it off for development.
    pipeline.STRICT = not a.not_strict and os.environ.get("LEDGER_STRICT_READ", "1") != "0"
    if bool(a.cert) != bool(a.key):
        sys.exit("--cert and --key go together.")
    CFG["all_inboxes"] = a.all_inboxes
    CFG["booth"] = a.booth
    CFG["users"] = {} if a.booth else userdb.load()
    CFG["local"] = not CFG["users"]
    CFG["host"] = a.host
    if a.proxy_origin:
        u = urlparse(a.proxy_origin)
        if u.scheme != "https" or not u.netloc or u.path not in ("", "/") or not is_loopback(a.host):
            sys.exit("--proxy-origin needs an https://host origin, and the server must listen on 127.0.0.1")
        CFG["proxy_origin"] = f"https://{u.netloc}"
        CFG["proxy_hosts"] = {u.netloc.lower()} | ({a.proxy_host.strip().lower()} if a.proxy_host else set())
    elif a.proxy_host:
        sys.exit("--proxy-host goes with --proxy-origin")
    CFG["tls"] = bool(a.cert)
    CFG["secure"] = bool(a.cert) or a.behind_tls_proxy
    if CFG["local"] and not is_loopback(a.host):
        sys.exit(f"No user accounts in {userdb.users_path()}. Add one first (python -m web.users add NAME --role admin); "
                 "without accounts Ledger Room only listens on 127.0.0.1.")
    if not is_loopback(a.host) and not CFG["tls"] and not a.behind_tls_proxy:
        sys.exit(f"Refusing to serve {a.host} over plain HTTP: passwords and session cookies would cross the LAN "
                 "unencrypted. Start with --cert CERT.pem --key KEY.pem, or with --behind-tls-proxy when an HTTPS "
                 "reverse proxy is the only way to reach this port.")
    ctx = None
    if CFG["tls"]:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(a.cert, a.key)
    host = "127.0.0.1" if a.host in ("0.0.0.0", "::") else a.host
    url = f"{'https' if CFG['tls'] else 'http'}://{host}:{a.port}"
    try:
        srv = Server((a.host, a.port), H)      # before the operation log is opened: a second start must not write to it
    except OSError as e:
        if e.errno not in (errno.EADDRINUSE, errno.EACCES):
            raise
        other = running_ledger_room(CFG["tls"], host, a.port)
        if other is None:
            sys.exit(f"連接埠 {a.port} 被別的程式佔用，Ledger Room 開不起來。關掉那個程式，或換一個號碼：啟動.bat --port {a.port + 10}")
        if bool(other.get("booth")) != a.booth:
            sys.exit(f"Ledger Room 已經用{'一般' if a.booth else '展示'}模式開著了。先關掉那個黑色視窗，再開一次。")
        print(f"Ledger Room 已經開著了，直接幫你打開網頁：{url}", flush=True)
        webbrowser.open(url)
        return
    srv.ssl_ctx = ctx
    CFG["port"] = srv.server_address[1]
    if a.booth:
        OUT = SAMPLES
    else:
        seed_samples()
        OPLOG = AuditLog(OUT / "oplog.jsonl", append=True)
    oplog("server_start", host=a.host, port=a.port, mode="single local user" if CFG["local"] else
          f"{len(CFG['users'])} accounts", key_file=str(keys.audit_key_path()), strict=pipeline.STRICT)
    threading.Thread(target=check_encryption, daemon=True).start()     # asks Windows, which can take seconds
    boxes = inboxes()
    real = [b["set"] for b in boxes if not b["synthetic"]]
    mode = ("single local user, no login (no accounts yet)" if CFG["local"]
            else f"login required, {len(CFG['users'])} account(s)")
    print(f"Ledger Room on {url}  [{mode}]  ({'real data: ' + ', '.join(real) if real else 'synthetic sample data only'}; "
          "no outbound network calls)")
    print("Ledger Room 開好了。這個視窗不要關，關掉程式就停了。\n"
          + (f"真實資料的收件匣：{'、'.join(real)}" if real else "目前只有示範資料。"), flush=True)
    for p in (p for b in boxes for p in b["problems"]):
        print(f"要修正：{p['zh']}", flush=True)
    if not a.no_preload and not a.booth:
        threading.Thread(target=preload, daemon=True).start()
    if a.open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:       # Ctrl+C in its window
        print("Ledger Room 關掉了。")


if __name__ == "__main__":
    try:
        main()
    except pipeline.UserError as e:
        sys.exit(e.zh)
