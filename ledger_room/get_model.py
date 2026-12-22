"""One-time model download (the only step that needs the internet).

python -m ledger_room.get_model                      # -> models\\Qwen3.5-2B-int4-ov in this folder (or $LEDGER_MODEL_DIR)
python -m ledger_room.get_model --repo OpenVINO/Qwen3.5-9B-int4-ov --dir D:\\models\\Qwen3.5-9B-int4-ov
"""
import argparse
import os
from pathlib import Path

NAME = "Qwen3.5-2B-int4-ov"
PROJECT_DIR = Path(__file__).resolve().parents[1] / "models" / NAME
COMMAND = r".venv\Scripts\python -m ledger_room.get_model"


def has_model(d: str | Path) -> bool:
    return all((Path(d) / f"openvino_language_model.{ext}").is_file() for ext in ("xml", "bin"))


def find_model_dir() -> str:
    """Where the reader's model is: LEDGER_MODEL_DIR, else models/ in the project folder, else E:\\models."""
    env = os.environ.get("LEDGER_MODEL_DIR")
    if env:
        return env
    return str(PROJECT_DIR) if has_model(PROJECT_DIR) else rf"E:\models\{NAME}"


def main() -> None:
    from huggingface_hub import snapshot_download
    found = find_model_dir()
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=f"OpenVINO/{NAME}")
    ap.add_argument("--dir", default=found if has_model(found) or os.environ.get("LEDGER_MODEL_DIR") else str(PROJECT_DIR))
    a = ap.parse_args()
    print(snapshot_download(a.repo, local_dir=a.dir))


if __name__ == "__main__":
    main()
