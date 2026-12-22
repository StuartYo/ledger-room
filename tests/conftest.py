"""Nothing a test does may land in the user's own LedgerRoom folder (%LOCALAPPDATA%): keys, log heads and accounts go to
a temporary folder. Set here, before any test module is imported, and inherited by the processes tests start."""
import os
import shutil
import tempfile

_secrets = tempfile.mkdtemp(prefix="ledger-room-tests-")
os.environ["LEDGER_SECRETS_DIR"] = _secrets
for _k in ("LEDGER_AUDIT_KEY_FILE", "LEDGER_USERS"):
    os.environ.pop(_k, None)


def pytest_unconfigure():
    shutil.rmtree(_secrets, ignore_errors=True)
