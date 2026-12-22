"""Make the finished checks that ship with the program (data/samples).

    python -m scripts.make_samples demo heldout

A fresh download has no model and no reads, so web/server.py copies these into data/out, and --booth shows them as
they are. Run this again after the rules or the reading code change: tests/test_booth.py says so when the shipped
answers no longer match. It starts from the model's saved replies in data/out/cache and never loads a model; photos
without a saved reply need one check with the model first (python -m ledger_room.pipeline --set demo).
Synthetic inboxes only.
"""
from __future__ import annotations

import argparse
import json
import shutil
import time

from ledger_room import pipeline, tight_boxes
from ledger_room.reader import Reader

SAMPLES = pipeline.DATA / "samples"
KEEP = ("result.json", "field_boxes.json", "crops")     # not the audit log: it names this computer
MODEL = "Qwen3.5-2B-int4-ov"                            # the model a normal check uses


class SavedReplies(Reader):
    """The reader without its model: it finishes the reads whose model replies are saved, with today's code."""

    def __init__(self):
        self.model_id, self.device = MODEL, "GPU"

    def generate(self, *args, **kw):
        raise SystemExit("a photo has no saved model reply: check this inbox with the model first "
                         "(python -m ledger_room.pipeline --set NAME)")


def make(set_name: str) -> str:
    cfg = json.loads((pipeline.DATA / set_name / "clients.json").read_text(encoding="utf-8"))
    if cfg.get("synthetic") is not True:
        raise SystemExit(f"{set_name} is not marked synthetic in its clients.json: its results do not go into git")
    run = f"{set_name}-{time.strftime('%Y%m%d-%H%M%S')}-sample"
    rdir, new = pipeline.OUT / "runs" / run, SAMPLES / "runs" / run
    try:
        # as the web app checks, but without the business register: the companies here are made up
        res = pipeline.audit(set_name, SavedReplies(), run_id=run, operator="local", platform="auto")
        tight_boxes.main([run])
        (rdir / "result.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for old in (SAMPLES / "runs").glob(f"{set_name}-*"):
            shutil.rmtree(old)
        new.mkdir(parents=True)
        for name in KEEP:
            shutil.move(rdir / name, new / name)
    finally:
        shutil.rmtree(rdir, ignore_errors=True)
    return run


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sets", nargs="+")
    pipeline.STRICT = True      # as the web app checks
    for s in ap.parse_args().sets:
        print(make(s))
