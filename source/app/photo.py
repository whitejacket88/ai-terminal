"""Your background photo: a copy, made smaller if needed, so the original can move and nothing in it (like where it was taken) comes along."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImageReader

from project import Problem

BIG = 3840
KINDS = "Photos (*.jpg *.jpeg *.png *.webp *.gif *.bmp *.tif *.tiff *.svg)"


def folder() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "background"


def use(path: str) -> str:
    """-> the name of the copy. A new name each time, so the page notices."""
    r = QImageReader(path)
    r.setDecideFormatFromContent(True)
    r.setAutoTransform(True)                       # phone photos: the right way up
    size = r.size()
    if size.isValid() and max(size.width(), size.height()) > BIG:
        r.setScaledSize(size.scaled(QSize(BIG, BIG), Qt.AspectRatioMode.KeepAspectRatio))
    image = r.read()
    if image.isNull():
        raise Problem("That file can't be opened as a photo.")
    for k in image.textKeys():
        image.setText(k, "")
    folder().mkdir(parents=True, exist_ok=True, mode=0o700)
    name = secrets.token_hex(6) + (".png" if image.hasAlphaChannel() else ".jpg")
    to = folder() / name
    if not image.save(str(to), None, 90):
        to.unlink(missing_ok=True)
        raise Problem("Couldn't save a copy of that photo.")
    to.chmod(0o600)
    drop(name)
    return name


def drop(but: str = "") -> None:
    for f in folder().glob("*"):
        if f.name != but and f.suffix in (".png", ".jpg"):
            f.unlink(missing_ok=True)
