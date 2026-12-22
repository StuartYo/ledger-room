"""Which files in an inbox are read, and the one picture of each document that every later step opens.

Every file under data/<set> is accounted for: it is a document (one per page of a PDF or a TIF), or it is in the unread
list with the reason. A file in the right folder that will not open is both: listed before the check, and held for a
person by the check.

A phone original (landscape pixels plus an EXIF "turn me" flag, 4000 pixels long), a HEIC or a PDF page is made once
into an upright JPEG of at most MAX_SIDE pixels under data/out/pages. OCR, the model, the zoomed second look, the
evidence crops and the web page all open that file, so a field's box means the same place everywhere. An upright JPG or
PNG within the limit is its own picture: same bytes, same cache key. The files in the inbox are never written to."""
from __future__ import annotations

import hashlib
import os
import re
import stat
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except (ImportError, OSError):      # optional: without it HEIC files are listed as unread
    pillow_heif = None
try:
    import pypdfium2 as pdfium
except (ImportError, OSError):      # optional: without it PDF files are listed as unread
    pdfium = None

# 1600 is the longest side in the measured sets, so none of their pictures change. It is also as far as the buyer-UBN
# crop reaches (a fixed 520 pixels, reader.zoom_vote): of 46 phone-size vouchers all 8 digit boxes are found on 22 at
# 1600, the same as on the originals, on 15 at 1700 and on none from 1800 up.
MAX_SIDE = 1600
PDF_DPI = 300           # a small receipt on its own page is not blown up to MAX_SIDE
AS_IS = {".jpg", ".jpeg", ".png"}
HEIC = {".heic", ".heif"}
TYPES = AS_IS | HEIC | {".tif", ".tiff", ".webp", ".bmp", ".pdf"}
SYSTEM_FILES = {"thumbs.db", "desktop.ini"}
_PAGE = re.compile(r"(.+) 第(\d+)頁")
_lock = threading.RLock()       # PDFium is not thread-safe, and a page asked for twice is made once


class Unreadable(Exception):
    """reason: a short code the web page has words for (i18n.js unreadWhy_*, unreadFix_*)."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, detail


def _reason(e: Exception) -> Unreadable:
    if isinstance(e, Unreadable):
        return e
    if isinstance(e, (Image.DecompressionBombError, MemoryError)):
        why = "too_big"
    elif isinstance(e, OSError) and e.errno:    # held by another program, or still only in the cloud
        why = "cannot_open"
    else:
        why = "damaged"
    return Unreadable(why, f"{type(e).__name__}: {e}")


@contextmanager
def _pdf(p: Path):
    if pdfium is None:
        raise Unreadable("no_pdf", "pypdfium2 is not installed")
    with _lock:
        try:
            pdf = pdfium.PdfDocument(p)
        except pdfium.PdfiumError as e:
            # a PDF without a single page fails to load with the code for "success"
            raise Unreadable({pdfium.raw.FPDF_ERR_PASSWORD: "password", pdfium.raw.FPDF_ERR_SECURITY: "password",
                              pdfium.raw.FPDF_ERR_SUCCESS: "no_pages"}.get(e.err_code, "damaged"), str(e)) from e
        try:
            yield pdf
        finally:
            pdf.close()


@lru_cache(maxsize=4096)
def _look(path: str, size: int, mtime_ns: int) -> tuple[int, bool]:
    """(number of pages, whether the file is its own picture), from the header. size and mtime_ns are only there so
    that a replaced file is looked at again. An error is raised, not remembered."""
    p = Path(path)
    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            with _pdf(p) as pdf:
                if len(pdf) == 0:
                    raise Unreadable("no_pages")
                return len(pdf), False
        if ext in HEIC and pillow_heif is None:
            raise Unreadable("no_heic", "pillow-heif is not installed")
        with Image.open(p) as im:
            as_is = (ext in AS_IS and im.format in ("JPEG", "MPO", "PNG") and max(im.size) <= MAX_SIDE
                     and im.getexif().get(0x0112, 1) not in range(2, 9))
            # only a TIF has pages: the second frame of a phone's MPO photo is its preview
            return (im.n_frames if im.format == "TIFF" else 1), as_is
    except Exception as e:      # the decoders raise all sorts of things on a damaged file
        raise _reason(e) from e


def look(p: Path) -> tuple[int, bool]:
    try:
        st = p.stat()
    except OSError as e:
        raise _reason(e) from e
    return _look(str(p), st.st_size, st.st_mtime_ns)


def split_page(p: Path) -> tuple[Path, int]:
    """'掃描.pdf 第2頁' -> (掃描.pdf, 2); any other path is page 1 of itself. A file that is read always ends in one of
    TYPES, so no file can be mistaken for a page."""
    m = _PAGE.fullmatch(p.name)
    return (p.with_name(m.group(1)), int(m.group(2))) if m else (p, 1)


def _made(src: Path, page: int, data: Path, out: Path) -> Path:
    """Where the picture of a page goes. The name changes when the file is replaced, so an old picture is never shown
    for a new file; the folders are those of the inbox, so a purge finds all of one client's."""
    st = src.stat()
    rel = src.relative_to(data)
    key = hashlib.sha256(f"{rel.as_posix()}|{st.st_size}|{st.st_mtime_ns}|{MAX_SIDE}".encode("utf-8")).hexdigest()[:24]
    return out / "pages" / rel.parent / f"{key}-{page}.jpg"


def _draw(src: Path, page: int) -> Image.Image:
    if src.suffix.lower() == ".pdf":
        with _pdf(src) as pdf:
            pdf.init_forms()        # filled-in form fields are only drawn after this
            pg = pdf[page - 1]
            # PDFium rounds the size up: half a pixel less keeps it within MAX_SIDE
            return pg.render(scale=min(PDF_DPI / 72, (MAX_SIDE - 0.5) / max(pg.get_size()))).to_pil().convert("RGB")
    with Image.open(src) as im:
        if im.format == "TIFF":
            im.seek(page - 1)
        im.draft(None, (MAX_SIDE, MAX_SIDE))    # a JPEG far above the limit is decoded at a half or a quarter
        if im.mode.startswith("I;16"):          # a 16-bit grey scan: convert() alone would turn it all white
            im = im.point(lambda v: v / 256).convert("L")
        im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return im


def picture(p: Path, data: Path, out: Path) -> Path:
    """The picture of one document (data/<set>/clients/<doc id>), made on first use. Raises Unreadable."""
    src, page = split_page(p)
    try:
        if look(src)[1]:
            return src
    except Unreadable:
        if src.suffix.lower() in AS_IS:     # the reader tries it and says what is wrong
            return src
        raise
    to = _made(src, page, data, out)
    with _lock:
        if not to.exists():
            try:
                im = _draw(src, page)
            except Exception as e:
                raise _reason(e) from e
            to.parent.mkdir(parents=True, exist_ok=True)
            tmp = to.with_suffix(f".{os.getpid()}.tmp")
            im.save(tmp, "JPEG", quality=95, subsampling=0)
            tmp.replace(to)
    return to


def _hidden(p: Path) -> bool:
    try:
        return bool(getattr(p.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_HIDDEN)
    except OSError:
        return False


def scan(set_name: str, data: Path, out: Path) -> tuple[list[dict], list[dict]]:
    """(documents, unread files) of one inbox, in the order of the file names.
    A document has doc_id, client_id, month and path, the picture to open. When that picture is not the file itself it
    also has source (picture() makes it from there), and page and pages when the file has several.
    An unread file has file (its path under data/<set>), reason, and doc_id when the check will hold it."""
    base = data / set_name
    docs: list[dict] = []
    unread: list[dict] = []

    def skip(p: Path, why: Unreadable, **kw) -> None:
        unread.append({"file": p.relative_to(base).as_posix(), "reason": why.reason, **kw})

    files = [Path(d) / n for d, _, ns in os.walk(base, followlinks=True,
                                                 onerror=lambda e: skip(Path(e.filename), _reason(e))) for n in ns]
    for p in sorted(files):
        rel = p.relative_to(base).parts
        typed = p.suffix.lower() in TYPES
        if p.name.startswith(".") or p.name.lower() in SYSTEM_FILES or not typed and (rel[0] != "clients" or _hidden(p)):
            continue
        if not typed:
            skip(p, Unreadable("type"))
            continue
        if rel[0] != "clients" or len(rel) != 4:
            skip(p, Unreadable("place"))
            continue
        cid, month = rel[1:3]
        d = {"doc_id": f"{cid}/{month}/{p.name}", "client_id": cid, "month": month, "path": p}
        try:
            n, as_is = look(p)
            for k in range(1, n + 1):
                q = p if n == 1 else p.with_name(f"{p.name} 第{k}頁")
                docs.append(d if as_is else d | {"doc_id": f"{cid}/{month}/{q.name}", "path": _made(p, k, data, out), "source": q}
                            | ({"page": k, "pages": n} if n > 1 else {}))
        except (Unreadable, OSError) as e:
            skip(p, _reason(e), doc_id=d["doc_id"])
            docs.append(d if p.suffix.lower() in AS_IS else d | {"source": p})
    return docs, unread
