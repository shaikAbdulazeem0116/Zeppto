from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from zippto_analysis.analysis import run_analysis  # noqa: E402
from zippto_analysis.reporting import build_reports  # noqa: E402


if __name__ == "__main__":
    result = run_analysis(ROOT)
    artifacts = build_reports(result)
    print(f"Analysis complete: {ROOT / 'data' / 'processed'}")
    for name, path in artifacts.items():
        print(f"{name}: {path}")
