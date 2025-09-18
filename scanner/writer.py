from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Sequence


def ensure_parent(path: Path) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)


def append_result(csv_path: Path, header: Sequence[str], row: Dict[str, object]) -> None:
    ensure_parent(csv_path)
    file_exists = csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=header)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)
