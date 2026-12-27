"""Production/development server launcher for NaijaSME Optimizer (FastAPI + Uvicorn)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import uvicorn


def main() -> None:
    host = os.environ.get("NAIJASME_HOST", "127.0.0.1")
    port = int(os.environ.get("NAIJASME_PORT", "8000"))
    reload_flag = os.environ.get("NAIJASME_RELOAD", "0") == "1"
    uvicorn.run(
        "naijasme.api.app:app",
        host=host,
        port=port,
        reload=reload_flag,
        log_level="info",
    )


if __name__ == "__main__":
    main()
