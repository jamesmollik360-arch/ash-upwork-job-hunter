"""Sync version.json from version.py and print APP_VERSION to stdout."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import version

out = {
    "version": version.APP_VERSION,
    "app_name": version.APP_NAME,
    "exe_name": version.APP_EXE_NAME,
    "inno_app_id": version.INNO_APP_ID,
}
(ROOT / "version.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
print(version.APP_VERSION)
