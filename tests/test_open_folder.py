"""POST /api/open-folder: the page asks this computer to show an inbox's voucher folder in the file explorer. Only for the
one person at this computer (no accounts, no proxy, no show table), and only for a folder the page lists itself."""
import json
import os

import pytest

from tests.test_web_review import _get, web  # noqa: F401  (fixture)
from tests.test_web_security import post
from web import server


@pytest.fixture
def opened(web, monkeypatch):  # noqa: F811
    port, _, _ = web
    seen = []
    monkeypatch.setattr(os, "startfile", lambda p: seen.append(str(p)), raising=False)
    return port, seen


def ask(port, set_name="heldout"):
    code, body, _ = post(port, "/api/open-folder", {"set": set_name})
    return code, json.loads(body)


def test_it_opens_the_clients_folder_of_a_listed_inbox(opened):
    port, seen = opened
    assert _get(port, "/api/me")[1]["open_folder"] is True
    assert ask(port)[0] == 200 and seen == [str(server.DATA / "heldout" / "clients")]


def test_a_new_inbox_gets_its_clients_folder(opened):
    port, seen = opened
    (server.DATA / "my_company").mkdir()
    (server.DATA / "my_company" / "clients.json").write_text('{"clients": []}', encoding="utf-8")
    assert ask(port, "my_company")[0] == 200
    assert seen == [str(server.DATA / "my_company" / "clients")] and (server.DATA / "my_company" / "clients").is_dir()


@pytest.mark.parametrize("name", ["", "nope", "..", "../..", "out", "heldout/clients", "C:\\Windows", "\\\\server\\share"])
def test_any_other_folder_is_refused(opened, name):
    port, seen = opened
    assert ask(port, name)[0] == 403 and seen == []


@pytest.mark.parametrize("cfg", [{"booth": True}, {"proxy_hosts": {"127.0.0.1:1"}}])
def test_it_is_off_for_a_show_table_and_behind_a_proxy(opened, monkeypatch, cfg):
    port, seen = opened
    for k, v in cfg.items():
        monkeypatch.setitem(server.CFG, k, v)
    assert _get(port, "/api/me")[1]["open_folder"] is False
    assert ask(port)[0] == 403 and seen == []


def test_it_is_off_where_there_are_accounts_or_no_file_explorer(opened, monkeypatch):
    port, seen = opened
    monkeypatch.setattr(server.H, "_session", lambda self: {"user": "amy", "role": "admin"})
    monkeypatch.setitem(server.CFG, "local", False)
    assert ask(port)[0] == 403 and seen == []
    monkeypatch.setitem(server.CFG, "local", True)
    monkeypatch.delattr(os, "startfile")
    assert _get(port, "/api/me")[1]["open_folder"] is False
    assert ask(port)[0] == 403


def test_a_folder_that_will_not_open_is_said(opened, monkeypatch):
    port, _ = opened

    def fail(p):
        raise OSError("no")
    monkeypatch.setattr(os, "startfile", fail)
    code, body = ask(port)
    assert code == 500 and body["error"] and body["error_en"]
