"""The numbers in the Chinese README must equal the results files (README.en.md has its own test)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TXT = (ROOT / "README.md").read_text(encoding="utf-8")


def _load(name):
    return json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))


def test_real_company_table():
    r = _load("results_real_company.json")["old_ledger_vs_ledger_room"]
    old = r["old_ledger"]
    assert f"{old['rows']} 張真實發票" in TXT
    assert f"| 原本的帳 | {old['wrong_rows']} 筆 | {old['wrong_rows']} 筆 |" in TXT
    for model, label in (("Qwen3.5-9B-int4-ov", "| 大模型（9B"), ("Qwen3.5-2B-int4-ov", "| 小模型（2B")):
        m = r["ledger_room_strict"][model]
        row = next(line for line in TXT.splitlines() if line.startswith(label))
        assert row.endswith(f"| {m['read_wrong']} 筆 | {m['wrong_and_not_held']} 筆 | {m['sent_to_a_person']} 張 |")


def test_public_photos_line():
    big = [_load(f)["conditions"]["strict"] for f in ("results_real_tw_strict.json", "results_real_tw2_strict.json")]
    small = [_load(f)["conditions"]["strict"] for f in ("results_real_tw_strict_2b.json", "results_real_tw2_strict_2b.json")]
    slipped = [sum(s["wrong_and_not_held"] for s in m) for m in (big, small)]
    assert f"{sum(s['photos'] for s in big)} 張公開的台灣發票" in TXT
    assert f"大模型 {slipped[0]} 張，小模型 {slipped[1]} 張" in TXT


def test_seconds_per_voucher():
    s = _load("results_same_host_cpu_vs_b70_live.json")["runs"]["GPU.1"]["sec_per_doc"]["mean"]
    assert f"大模型每張約 {round(s)} 秒" in TXT
