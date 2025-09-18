from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".gif",
    ".webp",
    ".tiff",
    ".tif",
}


def iter_image_files(root: Path) -> Iterable[Path]:
    """Yield image paths in lexical order."""
    for current_root, dirnames, filenames in os.walk(root, topdown=True):
        dirnames.sort()
        filenames.sort()
        for name in filenames:
            if Path(name).suffix.lower() in IMAGE_EXTENSIONS:
                yield Path(current_root) / name
