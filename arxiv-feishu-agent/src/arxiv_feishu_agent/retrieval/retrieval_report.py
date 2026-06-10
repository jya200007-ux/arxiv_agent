from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def save_retrieval_report(
    report_dir: Path,
    report: dict[str, Any],
    date_str: str,
) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"retrieval_report_{date_str}.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return report_path
