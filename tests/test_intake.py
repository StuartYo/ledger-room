"""Every file in a client folder is read or listed with the reason (ledger_room/intake.py), and OCR, the model, the
evidence crops and the web page all see one upright picture of it. The files are drawn here; no real vouchers."""
import hashlib
import json
import os

import pytest
from PIL import Image

from ledger_room import intake, pipeline, privacy
from tests.test_web_review import CLIENT, KEY, _get, web  # noqa: F401
from tests.test_web_security import req

RED, BLUE, GREEN = (220, 30, 30), (30, 30, 220), (30, 160, 30)


def picture(w=600, h=800, corner=RED):
    """A white page with a coloured block in its top left corner, so a turned picture is seen to be turned."""
    im = Image.new("RGB", (w, h), "white")
    im.paste(corner, (0, 0, w // 4, h // 4))
    return im


def corner(im):
    """The colour of the block, where an upright picture has it."""
    px = im.convert("RGB").getpixel((im.width // 8, im.height // 8))
    return min((RED, BLUE, GREEN, (255, 255, 255)), key=lambda c: sum(abs(a - b) for a, b in zip(c, px)))


def save_phone_photo(path, w=3024, h=4032):
    """As a phone writes it: the sensor's landscape pixels, and EXIF orientation 6 to say 'turn me'."""
    exif = Image.Exif()
    exif[0x0112] = 6
    picture(w, h).transpose(Image.Transpose.ROTATE_90).save(path, "JPEG", quality=90, exif=exif)


def pdf_bytes(kids="", trailer=""):
    """The smallest PDF file there is, for the two kinds Pillow cannot write: no pages, and password protected."""
    objs = ["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Kids[{kids}]/Count {len(kids.split()) // 3}>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>"]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += f"{i} 0 obj{o}endobj\n".encode()
    x = len(out)
    out += b"xref\n0 4\n0000000000 65535 f \n" + b"".join(f"{a:010d} 00000 n \n".encode() for a in at)
    return out + f"trailer<</Size 4/Root 1 0 R{trailer}>>\nstartxref\n{x}\n%%EOF".encode()


LOCKED = pdf_bytes("3 0 R", f"/ID[<{'00' * 16}><{'00' * 16}>]/Encrypt<</Filter/Standard/V 1/R 2/P -4"
                            f"/O<{'11' * 32}>/U<{'22' * 32}>>>")


@pytest.fixture
def box(tmp_path, monkeypatch):
    """An inbox with one client; returns the month folder C01/2026-09."""
    monkeypatch.setattr(pipeline, "DATA", tmp_path / "data")
    monkeypatch.setattr(pipeline, "OUT", tmp_path / "data" / "out")
    monkeypatch.setenv("LEDGER_SECRETS_DIR", str(tmp_path / "secrets"))
    month = tmp_path / "data" / "t" / "clients" / "C01" / "2026-09"
    month.mkdir(parents=True)
    (tmp_path / "data" / "t" / "clients.json").write_text(json.dumps({"clients": [CLIENT]}), encoding="utf-8")
    return month


class Reader:
    """Stands in for the model: opens the file it is given, as the real one does, and notes what it saw."""
    model_id, device = "fake", "CPU"

    def __init__(self):
        self.seen = {}

    def read_raw(self, path):
        im = Image.open(path)
        im.load()
        self.seen[str(path)] = (im.size, corner(im), im.getexif().get(0x0112))
        return {"timing": {"total_s": 0.01}, "image_size": list(im.size)}

    def read(self, path, raw):
        w, h = raw["image_size"]
        return {"fields": {"doc_type": "receipt", "total": 100, "items": []}, "provenance": {"total": "unconfirmed"},
                "boxes": {"total": [0, 0, w // 4, h // 4]}, "timing": raw["timing"], "image_size": raw["image_size"],
                "ocr_lines": []}


def check(monkeypatch=None):
    r = Reader()
    return pipeline.audit("t", r, cache=False, on_read_error="hold"), r


def names(docs):
    return [d["doc_id"].removeprefix("C01/2026-09/") for d in docs]


def unread():
    return {u["file"].removeprefix("clients/"): u["reason"] for u in pipeline.unread_files("t")}


@pytest.mark.parametrize("name", ["a.jpg", "a.JPEG", "a.png", "a.tif", "a.TIFF", "a.webp", "a.bmp", "a.heic", "a.HEIF",
                                  "a.pdf"])
def test_every_format_is_read(box, name):
    if name.lower().endswith((".heic", ".heif")):
        pytest.importorskip("pillow_heif").from_pillow(picture()).save(box / name)
    else:
        if name == "a.pdf":
            pytest.importorskip("pypdfium2")
        picture().save(box / name)
    res, r = check()
    assert [d["doc_id"] for d in res["docs"]] == [f"C01/2026-09/{name}"] and unread() == {}
    (size, col, _), = r.seen.values()
    assert col == RED and abs(size[0] / size[1] - 0.75) < 0.01
    assert "read_failed" not in res["docs"][0]


@pytest.mark.parametrize("name", ["scan.pdf", "scan.tif"])
def test_each_page_is_a_document_of_its_own_and_says_which_page(box, name):
    pytest.importorskip("pypdfium2")
    pages = [picture(corner=c) for c in (RED, BLUE, GREEN)]
    pages[0].save(box / name, save_all=True, append_images=pages[1:])
    before = (box / name).read_bytes()
    _, docs = pipeline.load_inbox("t")
    assert names(docs) == [f"{name} 第1頁", f"{name} 第2頁", f"{name} 第3頁"]
    assert [(d["page"], d["pages"]) for d in docs] == [(1, 3), (2, 3), (3, 3)]
    res, r = check()
    assert [r.seen[str(d["path"])][1] for d in docs] == [RED, BLUE, GREEN]
    assert len({d["image"] for d in res["docs"]}) == 3
    assert [p.name for p in box.iterdir()] == [name] and (box / name).read_bytes() == before


def test_a_phone_photo_is_turned_upright_and_shrunk_for_every_step(box):
    save_phone_photo(box / "IMG_1.jpg")
    before = (box / "IMG_1.jpg").read_bytes()
    res, r = check()
    (size, col, exif), = r.seen.values()
    assert col == RED and size == (1200, 1600) and max(size) == intake.MAX_SIDE and exif is None
    assert res["docs"][0]["image_size"] == [1200, 1600]
    ev, = [v for e in res["exceptions"] for v in e["evidence"] if v["field"] == "total"]
    assert corner(Image.open(pipeline.OUT / ev["crop"])) == RED      # the box lands on the same spot of the same picture
    assert (box / "IMG_1.jpg").read_bytes() == before
    log = (pipeline.OUT / "runs" / res["summary"]["run_id"] / "audit_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(log[1])["source_sha256"] == hashlib.sha256(before).hexdigest()


def test_the_preview_inside_a_phone_photo_is_not_a_second_page(box):
    picture(3000, 4000).save(box / "a.jpg", format="MPO", save_all=True, append_images=[picture(300, 400)])
    assert Image.open(box / "a.jpg").n_frames == 2
    assert names(pipeline.load_inbox("t")[1]) == ["a.jpg"]


def test_an_iphone_heic_is_turned_once(box):
    """An iPhone turns the picture in the HEIC container and repeats it in the EXIF."""
    pytest.importorskip("pillow_heif")
    exif = Image.Exif()
    exif[0x0112] = 6
    picture(900, 1200).transpose(Image.Transpose.ROTATE_90).save(box / "IMG_1.HEIC", exif=exif.tobytes())
    assert (box / "IMG_1.HEIC").read_bytes().count(b"irot") == 1
    _, r = check()
    assert list(r.seen.values()) == [((900, 1200), RED, None)]


def test_fax_and_16_bit_scans_keep_their_text(box):
    grey = Image.new("I;16", (600, 800), 65535)
    grey.paste(20000, (0, 0, 150, 200))
    grey.save(box / "grey.tif")
    picture(3000, 4000).convert("1").save(box / "fax.tif", compression="group4")
    _, docs = pipeline.load_inbox("t")
    pipeline.read_docs(docs, Reader())
    for d in docs:
        im = Image.open(d["path"]).convert("L")
        block = im.resize((1, 1), box=(0, 0, im.width // 4, im.height // 4), resample=Image.BOX).getpixel((0, 0))
        assert block < 150 and im.getpixel((im.width // 2, im.height // 2)) > 250, d["doc_id"]


def test_a_large_photo_is_only_shrunk_and_a_small_turned_one_only_turned(box):
    picture(3000, 2000).save(box / "large.jpg")
    save_phone_photo(box / "turned.jpg", 600, 800)
    _, r = check()
    assert [v[0] for v in r.seen.values()] == [(1600, 1067), (600, 800)] and {v[1] for v in r.seen.values()} == {RED}


def test_an_upright_photo_within_the_limit_is_used_as_it_is(box):
    picture(1200, 1600).save(box / "a.jpg")
    exif = Image.Exif()
    exif[0x0112] = 1
    picture().save(box / "b.jpg", exif=exif)
    picture().save(box / "c.png")
    _, docs = pipeline.load_inbox("t")
    assert [d["path"] for d in docs] == [box / "a.jpg", box / "b.jpg", box / "c.png"]
    assert all(set(d) == {"doc_id", "client_id", "month", "path"} for d in docs)
    res, r = check()
    assert list(r.seen) == [str(d["path"]) for d in docs] and not (pipeline.OUT / "pages").exists()


def test_the_test_sets_are_read_from_their_own_files():
    """The measured results were read from these files: none of them may go through a converted copy."""
    n = 0
    for cj in sorted(pipeline.DATA.glob("*/clients.json")):
        if cj.parent.name.startswith("private"):
            continue
        _, docs = pipeline.load_inbox(cj.parent.name)
        assert all(d["path"] == cj.parent / "clients" / d["doc_id"] for d in docs), cj.parent.name
        assert pipeline.unread_files(cj.parent.name) == []
        n += len(docs)
    assert n > 300


def test_a_file_in_the_wrong_folder_or_of_the_wrong_kind_is_listed(box):
    clients = box.parents[1]
    (box / "發票").mkdir()
    for p in (clients.parent / "beside.jpg", clients / "top.jpg", box.parent / "client.jpg", box / "發票" / "deep.jpg", box / "ok.jpg"):
        picture().save(p)
    picture().save(clients / "top.pdf")
    for n in ("list.xlsx", "photos.zip", "no_extension"):
        (box / n).write_bytes(b"x")
    for n in ("Thumbs.db", "desktop.ini", ".DS_Store", "._ok.jpg"):
        (box / n).write_bytes(b"x")
    _, docs = pipeline.load_inbox("t")
    assert names(docs) == ["ok.jpg"]
    files = {u["file"]: u["reason"] for u in pipeline.unread_files("t")}
    assert files == {"beside.jpg": "place", "clients/top.jpg": "place", "clients/top.pdf": "place",
                     "clients/C01/client.jpg": "place", "clients/C01/2026-09/發票/deep.jpg": "place",
                     "clients/C01/2026-09/list.xlsx": "type", "clients/C01/2026-09/photos.zip": "type",
                     "clients/C01/2026-09/no_extension": "type"}


def test_a_file_that_cannot_be_opened_is_listed_held_and_does_not_stop_the_batch(box, monkeypatch):
    pytest.importorskip("pypdfium2")
    picture().save(box / "a_ok.jpg")
    picture().save(box / "z_ok.jpg")
    (box / "empty.jpg").write_bytes(b"")
    (box / "cut.pdf").write_bytes(b"%PDF-1.4 cut off")
    (box / "bad.tif").write_bytes(b"II*\0nothing here")
    (box / "locked.pdf").write_bytes(LOCKED)
    (box / "nopage.pdf").write_bytes(pdf_bytes())
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 600 * 800)
    picture(1200, 1601).save(box / "huge.bmp")
    want = {"empty.jpg": "damaged", "cut.pdf": "damaged", "bad.tif": "damaged", "locked.pdf": "password",
            "nopage.pdf": "no_pages", "huge.bmp": "too_big"}
    assert unread() == {f"C01/2026-09/{k}": v for k, v in want.items()}
    assert {u["doc_id"] for u in pipeline.unread_files("t")} == {f"C01/2026-09/{k}" for k in want}
    res, r = check()
    assert len(r.seen) == 2                                 # both good photos were read, first and last
    held = {e["doc_id"].split("/")[-1]: e["reason"] for e in res["exceptions"] if e.get("reason")}
    assert held == want | {"empty.jpg": "read_error"}       # a JPG is still tried by the reader, as before
    log = (pipeline.OUT / "runs" / res["summary"]["run_id"] / "audit_log.jsonl").read_text(encoding="utf-8")
    assert len(json.loads(log.splitlines()[0])["unread"]) == len(want)


def test_a_file_cut_off_while_copying_goes_to_a_person(box):
    picture().save(box / "ok.jpg")
    picture(2000, 3000).save(box / "half.webp", quality=95)
    b = (box / "half.webp").read_bytes()
    (box / "half.webp").write_bytes(b[:len(b) // 2])
    res, r = check()
    assert len(r.seen) == 1
    assert [d["doc_id"] for d in res["docs"] if d.get("read_failed")] == ["C01/2026-09/half.webp"]


def test_a_file_another_program_holds_is_listed_and_read_once_it_is_free(box, monkeypatch):
    picture().save(box / "a.webp")
    real = Image.open

    def busy(p, *a, **k):
        raise PermissionError(13, "used by another process", str(p))
    monkeypatch.setattr(Image, "open", busy)
    assert unread() == {"C01/2026-09/a.webp": "cannot_open"}
    monkeypatch.setattr(Image, "open", real)
    assert unread() == {}


def test_without_the_heic_and_pdf_packages_those_files_are_listed_and_the_rest_is_read(box, monkeypatch):
    monkeypatch.setattr(intake, "pillow_heif", None)
    monkeypatch.setattr(intake, "pdfium", None)
    picture().save(box / "a.jpg")
    picture().save(box / "b.pdf")
    (box / "c.heic").write_bytes(b"\0\0\0\x18ftypheic")
    assert unread() == {"C01/2026-09/b.pdf": "no_pdf", "C01/2026-09/c.heic": "no_heic"}
    res, r = check()
    assert list(r.seen) == [str(box / "a.jpg")]


def test_a_replaced_file_gets_a_new_picture(box):
    save_phone_photo(box / "a.jpg", 600, 800)
    _, (d,) = pipeline.load_inbox("t")
    pipeline.read_docs([d], Reader())
    picture(2000, 2000, BLUE).save(box / "a.jpg")
    _, (d2,) = pipeline.load_inbox("t")
    r = Reader()
    pipeline.read_docs([d2], r)
    assert d2["path"] != d["path"] and [v[1] for v in r.seen.values()] == [BLUE]


def test_the_inbox_api_lists_unread_files_before_any_check_and_serves_the_picture(web):  # noqa: F811
    pytest.importorskip("pypdfium2")
    port, out, _ = web
    month = out.parent / "heldout" / "clients" / "C01" / "2026-09"
    save_phone_photo(month / "phone.jpg")
    pages = [picture(corner=RED), picture(corner=BLUE)]
    pages[0].save(month / "掃描.pdf", save_all=True, append_images=pages[1:])
    (month / "locked.pdf").write_bytes(LOCKED)
    picture().save(month.parent / "loose.png")
    code, box = _get(port, "/api/inbox?set=heldout")
    assert code == 200
    assert {(u["file"], u["reason"], u.get("doc_id")) for u in box["unread"]} >= {
        ("clients/C01/loose.png", "place", None),
        ("clients/C01/2026-09/locked.pdf", "password", "C01/2026-09/locked.pdf")}
    assert box["skipped"] == [u["file"] for u in box["unread"]]
    docs = {d["doc_id"]: d for d in box["docs"]}
    assert not any(k in d for d in docs.values() for k in ("path", "source"))
    two = docs["C01/2026-09/掃描.pdf 第2頁"]
    assert (two["page"], two["pages"]) == (2, 2)
    for doc_id, col, size in (("C01/2026-09/phone.jpg", RED, (1200, 1600)), (two["doc_id"], BLUE, None)):
        code, body, r = _img(port, docs[doc_id]["image"])
        assert code == 200 and r.getheader("Content-Type") == "image/jpeg"
        p = out.parent / "got.jpg"
        p.write_bytes(body)
        im = Image.open(p)
        assert corner(im) == col and size in (None, im.size) and not im.getexif()
    assert _img(port, "heldout/clients/C01/2026-09/locked.pdf")[0] == 404
    assert _img(port, "heldout/clients.json")[0] == 404
    made = next((out / "pages").rglob("*.jpg")).relative_to(out.parent).as_posix()
    assert _img(port, made)[0] == 404                       # nothing under data/out is served by name


def _img(port, image):
    from urllib.parse import quote
    return req(port, "GET", "/img/" + quote(image))


def test_purge_removes_the_converted_pictures_and_what_was_read_from_them(box):
    pytest.importorskip("pypdfium2")
    save_phone_photo(box / "a.jpg")
    picture().save(box / "b.pdf")
    other = box.parents[1] / "C02" / "2026-09"
    other.mkdir(parents=True)
    save_phone_photo(other / "a.jpg")
    cj = box.parents[2] / "clients.json"
    cj.write_text(json.dumps({"clients": [CLIENT, CLIENT | {"id": "C02"}]}), encoding="utf-8")
    check()
    (box / "b.pdf").unlink()           # deleted by hand before the contract ended: its picture still goes
    pages, cache = pipeline.OUT / "pages", pipeline.OUT / "cache"
    mine = [p for p in pages.rglob("*.jpg") if "C01" in p.parts]
    shas = {hashlib.sha256(p.read_bytes()).hexdigest()[:24] for p in mine}
    assert len(mine) == 2 and sum(p.name[:24] in shas for p in cache.iterdir()) == 4
    privacy.purge("C01", reason="contract ended", set_name="t", data_dir=pipeline.DATA, key=KEY)
    assert [p for p in pages.rglob("*.jpg") if "C01" in p.parts] == []
    assert not any(p.name[:24] in shas for p in cache.iterdir())
    assert len(list(pages.rglob("*.jpg"))) == 1             # the other client keeps theirs, though the photo is the same


def test_every_reason_has_words_in_both_languages():
    js = (pipeline.ROOT / "web" / "static" / "i18n.js").read_text(encoding="utf-8")
    zh, en = js.split("\n  en: {", 1)
    for r in ("type", "place", "damaged", "password", "no_pages", "too_big", "cannot_open", "no_heic", "no_pdf"):
        for k in (f"unreadWhy_{r}:", f"unreadFix_{r}:"):
            assert k in zh and k in en, k


def test_hidden_files_are_left_out_on_windows(box):
    if os.name != "nt":
        pytest.skip("Windows file attribute")
    import ctypes
    (box / "~$list.xlsx").write_bytes(b"x")
    picture().save(box / "hidden.jpg")
    for n in ("~$list.xlsx", "hidden.jpg"):
        ctypes.windll.kernel32.SetFileAttributesW(str(box / n), 2)
    assert unread() == {} and names(pipeline.load_inbox("t")[1]) == ["hidden.jpg"]      # a photo is read all the same
