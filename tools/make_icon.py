"""Tạo assets/app.ico (con dấu 译 đỏ son) cho exe, từ đúng hàm vẽ logo trong app (qt_widgets.seal_pixmap).

Chạy: python tools/make_icon.py
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def png_bytes(pixmap):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(data)


def write_ico(path, images):
    """ICO chứa ảnh PNG (Windows Vista trở lên đọc được mọi cỡ)."""
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, blob in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        blobs += blob
    with open(path, "wb") as fh:
        fh.write(header + entries + blobs)


def main():
    app = QGuiApplication(sys.argv)  # noqa: F841 — cần cho QPixmap/QFont
    from qt_widgets import seal_pixmap
    out = os.path.join(ROOT, "assets", "app.ico")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_ico(out, [(size, png_bytes(seal_pixmap(size))) for size in SIZES])
    print(out)


if __name__ == "__main__":
    main()
