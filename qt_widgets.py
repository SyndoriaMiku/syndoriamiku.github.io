"""Thành phần Qt dùng chung (builder.py, editor.py, studio.py): theme "Mực đêm", icon, ô nhập gõ IME
tốt, thanh tìm kiếm, hộp thoại, lưu vị trí cửa sổ, chuyển việc từ luồng nền về luồng giao diện."""
import re
import sys

from PySide6.QtCore import QByteArray, QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QIcon, QInputMethodEvent, QKeySequence, QPainter, QPalette,
                           QPixmap, QShortcut, QTextCharFormat, QTextCursor)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QVBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QTextEdit, QWidget)

import translator_core as core
from translator_core import BG, PANEL, FIELD, MUTED, TEXT

# ── Theme "Mực đêm": một dải xám than trung tính, một điểm nhấn đỏ son (mực con dấu) dùng rất ít ──
SIDEBAR = "#18181a"     # thanh bên
RAISED = "#1e1e20"      # nút, ô nhập
HOVER = "#262628"       # rê chuột / mục đang chọn
LINE = "#2a2a2c"        # đường kẻ mảnh (~8% trắng trên nền)
TEXT2 = "#a3a3a3"       # chữ phụ
FAINT = "#5c5c5c"       # số lề, trang trí (không dùng cho chữ cần đọc)
ACCENT = "#c8553d"      # đỏ son: logo, kết quả tìm, mục quan trọng
OK_GREEN = "#7fb88d"
WARN = "#d6b25e"
ERROR = "#e0806b"
HINT = "#8a8a8a"
SELECT = "#2e2e31"      # nền dòng được chọn trong bảng/danh sách
MONO = "Cascadia Mono"
CN_FONT = "Microsoft YaHei UI"

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 10pt; }}
QLabel {{ background: transparent; }}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 8px; padding: 5px 8px;
    selection-background-color: #5a2f26; selection-color: #ffffff; }}
QPlainTextEdit, QTextEdit {{ background: {PANEL}; border-radius: 12px; padding: 8px; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: #4a4a4e; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE};
    selection-background-color: {HOVER}; outline: 0; }}
QPushButton {{ background: {RAISED}; color: #d4d4d4; border: 1px solid {LINE}; border-radius: 8px;
    padding: 6px 12px; }}
QPushButton:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton:pressed {{ background: #222224; }}
QPushButton:disabled {{ color: #5c5c5c; background: {RAISED}; }}
QPushButton:focus {{ border-color: #4a4a4e; }}
QPushButton[kind="primary"] {{ background: {TEXT}; color: {BG}; border-color: {TEXT}; font-weight: 500; }}
QPushButton[kind="primary"]:hover {{ background: #ffffff; color: {BG}; }}
QPushButton[kind="primary"]:disabled {{ background: #3a3a3c; border-color: #3a3a3c; color: #8a8a8a; }}
QPushButton[kind="danger"] {{ color: {ERROR}; }}
QPushButton[kind="danger"]:hover {{ background: #2a1d1a; color: #f09a86; }}
QPushButton[kind="ghost"] {{ background: transparent; border-color: transparent; color: {TEXT2}; }}
QPushButton[kind="ghost"]:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton[kind="nav"] {{ background: transparent; border: none; color: {TEXT2}; text-align: left;
    padding: 0 8px; }}
QPushButton[kind="nav"]:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton[kind="nav"]:checked {{ background: {HOVER}; color: {TEXT}; }}
QCheckBox, QRadioButton {{ background: transparent; spacing: 8px; color: #d4d4d4; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid #4a4a4e;
    background: {RAISED}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {TEXT}; border-color: {TEXT}; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: #8a8a8a; }}
QTreeWidget, QListWidget, QTableWidget {{ background: {PANEL}; alternate-background-color: #1f1f20;
    border: 1px solid {LINE}; border-radius: 12px; selection-background-color: {SELECT};
    selection-color: #ffffff; outline: 0; gridline-color: {LINE}; }}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; }}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{ background: {SELECT};
    color: #ffffff; border: none; }}
QTreeView::item:hover, QListView::item:hover {{ background: #232325; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {PANEL}; color: {HINT}; border: none; border-bottom: 1px solid {LINE};
    padding: 6px 8px; font-weight: 500; }}
QProgressBar {{ background: {RAISED}; border: none; border-radius: 2px; }}
QProgressBar::chunk {{ background: {TEXT2}; border-radius: 2px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #333336; border-radius: 3px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #4a4a4e; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; width: 0;
    background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #333336; border-radius: 3px; min-width: 28px; }}
QSplitter::handle {{ background: transparent; }}
QMenu {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 16px; border-radius: 6px; }}
QMenu::item:selected {{ background: {HOVER}; }}
QMenu::item:disabled {{ color: #5c5c5c; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px 6px; }}
QMessageBox QLabel {{ color: {TEXT}; }}
"""


# ───────────────────────── icon (lucide, nét 1.5) ─────────────────────────

_ICONS = {
    "languages": '<path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/>'
                 '<path d="m22 22-5-10-5 10"/><path d="M14 18h6"/>',
    "library": '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5'
               'a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "folder-open": '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4'
                   'a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>'
               '<path d="M12 7v5l4 2"/>',
    "scan": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/>'
            '<path d="M7 21H5a2 2 0 0 1-2-2v-2"/><circle cx="12" cy="12" r="3"/><path d="m16 16-1.9-1.9"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704'
           'a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r="1"/>',
    "cloud": '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "replace": '<path d="M14 4a1 1 0 0 1 1-1"/><path d="M15 10a1 1 0 0 1-1-1"/><path d="M21 4a1 1 0 0 0-1-1"/>'
               '<path d="M21 9a1 1 0 0 1-1 1"/><path d="m3 7 3 3 3-3"/><path d="M6 10V5a2 2 0 0 1 2-2h2"/>'
               '<rect x="3" y="14" width="7" height="7" rx="1"/>',
    "trash": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/>'
             '<path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
    "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    "save": '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5'
            'a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"/><path d="M7 3v4a1 1 0 0 0 1 1h7"/>',
    "book-plus": '<path d="M12 7v6"/><path d="M9 10h6"/><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18'
                 'a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
             '<path d="M12 9v4"/><path d="M12 17h.01"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>'
               '<path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
    "pen": '<path d="M12 20h9"/><path d="M16.376 3.622a1 1 0 0 1 3.002 3.002L7.368 18.635a2 2 0 0 1-.855.506'
           'l-2.872.838a.5.5 0 0 1-.62-.62l.838-2.872a2 2 0 0 1 .506-.854z"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><path d="M8.12 8.12 12 12"/><path d="M20 4 8.12 15.88"/>'
                '<circle cx="6" cy="18" r="3"/><path d="M14.8 14.8 20 20"/>',
    "file-json": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
                 '<path d="M10 12a1 1 0 0 0-1 1v1a1 1 0 0 1-1 1 1 1 0 0 1 1 1v1a1 1 0 0 0 1 1"/>'
                 '<path d="M14 18a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1 1 1 0 0 1-1-1v-1a1 1 0 0 0-1-1"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "text-select": '<path d="M5 3a2 2 0 0 0-2 2"/><path d="M19 3a2 2 0 0 1 2 2"/><path d="M21 19a2 2 0 0 1-2 2"/>'
                   '<path d="M5 21a2 2 0 0 1-2-2"/><path d="M9 3h1"/><path d="M9 21h1"/><path d="M14 3h1"/>'
                   '<path d="M14 21h1"/><path d="M3 9v1"/><path d="M21 9v1"/><path d="M3 14v1"/><path d="M21 14v1"/>'
                   '<path d="M7 8h8"/><path d="M7 12h10"/><path d="M7 16h6"/>',
    "copy": '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10'
            'c1.1 0 2 .9 2 2"/>',
    "square": '<rect width="18" height="18" x="3" y="3" rx="2"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "arrow-up-to-line": '<path d="M5 3h14"/><path d="m18 13-6-6-6 6"/><path d="M12 7v14"/>',
}
_icon_cache = {}


def icon(name, color=TEXT2, size=16):
    """QIcon nét (lucide, nét 1.5) tô theo màu chữ; vẽ ở 2x cho màn hình HiDPI."""
    key = (name, color, size)
    if key not in _icon_cache:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
               f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>')
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        pixmap = QPixmap(size * 2, size * 2)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        pixmap.setDevicePixelRatio(2)
        _icon_cache[key] = QIcon(pixmap)
    return _icon_cache[key]


def seal_pixmap(size, radius_ratio=0.22):
    """Con dấu 译 ("dịch") đỏ son: logo và icon của app."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(ACCENT))
    painter.drawRoundedRect(QRectF(0, 0, size, size), size * radius_ratio, size * radius_ratio)
    font = QFont(CN_FONT)
    font.setPixelSize(max(8, round(size * 0.64)))
    font.setWeight(QFont.Bold)   # nét đậm như nét khắc con dấu
    painter.setFont(font)
    painter.setPen(QColor("#fff4ef"))
    painter.drawText(QRectF(0, -size * 0.02, size, size), Qt.AlignCenter, "译")
    painter.end()
    return pixmap


def app_icon():
    result = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        result.addPixmap(seal_pixmap(size))
    return result


def apply_theme(app, app_id="SyndoriaMiku.StoryStudio"):
    """Font, stylesheet và icon cho cả app. Gọi trước khi tạo cửa sổ.

    Windows gom tiến trình python/pythonw vào icon Python trên taskbar; đặt AppUserModelID riêng để
    taskbar dùng icon của cửa sổ (con dấu 译)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass
    families = set(QFontDatabase.families())
    ui = next((f for f in ("Segoe UI Variable Text", "Segoe UI") if f in families), app.font().family())
    font = QFont(ui, 10)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    global MONO
    MONO = next((f for f in ("Cascadia Mono", "Consolas") if f in families), "monospace")
    palette = app.palette()   # một số widget vẽ vùng chọn bằng palette chứ không theo stylesheet
    for role, color in ((QPalette.Highlight, SELECT), (QPalette.HighlightedText, "#ffffff"),
                        (QPalette.Window, BG), (QPalette.Base, PANEL), (QPalette.Text, TEXT),
                        (QPalette.WindowText, TEXT), (QPalette.PlaceholderText, HINT)):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())


def mono_css(size=9, color=HINT):
    return f"font-family: '{MONO}'; font-size: {size}pt; color: {color};"


# ───────────────────────── gõ IME ─────────────────────────

def plain_preedit(event):
    """Bỏ gạch chân (và mọi định dạng) bộ gõ gắn cho chữ đang gõ dở; giữ con trỏ và chữ đã chốt."""
    attrs = []
    for a in event.attributes():
        if a.type == QInputMethodEvent.TextFormat:
            fmt = QTextCharFormat()
            fmt.setUnderlineStyle(QTextCharFormat.NoUnderline)
            a = QInputMethodEvent.Attribute(a.type, a.start, a.length, fmt)
        attrs.append(a)
    clean = QInputMethodEvent(event.preeditString(), attrs)
    clean.setCommitString(event.commitString(), event.replacementStart(), event.replacementLength())
    return clean


class LineEdit(QLineEdit):
    def inputMethodEvent(self, event):
        super().inputMethodEvent(plain_preedit(event))


class PlainTextEdit(QPlainTextEdit):
    def inputMethodEvent(self, event):
        super().inputMethodEvent(plain_preedit(event))


class _Gutter(QWidget):
    def __init__(self, edit):
        super().__init__(edit)
        self.edit = edit

    def sizeHint(self):
        return QSize(self.edit.gutter_width(), 0)

    def paintEvent(self, event):
        self.edit.paint_gutter(event)


class GutterEdit(PlainTextEdit):
    """Ô văn bản có cột số đoạn bên trái (chỉ đánh số dòng có chữ, đúng cách đếm đoạn khi dịch)."""

    def __init__(self, *args):
        super().__init__(*args)
        self._gutter = _Gutter(self)
        self.blockCountChanged.connect(lambda _n: self._update_width())
        self.updateRequest.connect(self._on_update)
        self._update_width()

    def gutter_width(self):
        digits = len(str(max(1, self.blockCount())))
        return 20 + self.fontMetrics().horizontalAdvance("9") * max(2, digits)

    def _update_width(self):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def _on_update(self, rect, dy):
        if dy:
            self._gutter.scroll(0, dy)
        else:
            self._gutter.update(0, rect.y(), self._gutter.width(), rect.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        r = self.contentsRect()
        self._gutter.setGeometry(r.left(), r.top(), self.gutter_width(), r.height())

    def paint_gutter(self, event):
        painter = QPainter(self._gutter)
        painter.fillRect(event.rect(), QColor(PANEL))
        font = QFont(MONO)
        font.setPointSizeF(max(7.0, self.font().pointSizeF() * 0.75))
        painter.setFont(font)
        painter.setPen(QColor(FAINT))
        block = self.firstVisibleBlock()
        number = sum(1 for b in _iter_blocks_before(block) if b.text().strip())
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        width = self._gutter.width() - 10
        while block.isValid() and top <= event.rect().bottom():
            height = round(self.blockBoundingRect(block).height())
            if block.text().strip():
                number += 1
                if block.isVisible() and top + height >= event.rect().top():
                    painter.drawText(0, top, width, self.fontMetrics().height() + 4, Qt.AlignRight | Qt.AlignVCenter,
                                     str(number))
            block = block.next()
            top += height
        painter.end()


def _iter_blocks_before(block):
    b = block.document().firstBlock()
    while b.isValid() and b.blockNumber() < block.blockNumber():
        yield b
        b = b.next()


def raw_text(edit):
    """Nội dung ô văn bản, giữ nguyên ký tự (toPlainText đổi nbsp thành dấu cách)."""
    return edit.document().toRawText().replace(" ", "\n")


def selected_text(edit):
    return edit.textCursor().selectedText().replace(" ", "\n")


def py_offset(text, qt_pos):
    """Vị trí QTextDocument (UTF-16) → chỉ số Python trong text."""
    if all(ord(ch) <= 0xFFFF for ch in text):
        return qt_pos
    units = 0
    for i, ch in enumerate(text):
        if units >= qt_pos:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(text)


def qt_offsets(text):
    """Hàm đổi chỉ số Python → vị trí QTextDocument (UTF-16): khác nhau khi có ký tự ngoài BMP."""
    if all(ord(ch) <= 0xFFFF for ch in text):
        return lambda i: i
    return lambda i: len(text[:i].encode("utf-16-le")) // 2


# ───────────────────────── luồng nền → giao diện ─────────────────────────

class UiBridge(QObject):
    """call(func, *args) an toàn từ mọi luồng: func chạy trên luồng giao diện."""
    _run = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._run.connect(self._invoke, Qt.QueuedConnection)

    def call(self, func, *args):
        self._run.emit(lambda: func(*args))

    @staticmethod
    def _invoke(job):
        try:
            job()
        except Exception as error:  # không để một callback hỏng làm sập app
            core.log(f"UI callback error: {error}")


# ───────────────────────── hộp thoại ─────────────────────────

def info(parent, title, text):
    QMessageBox.information(parent, title, text)


def warn(parent, title, text):
    QMessageBox.warning(parent, title, text)


def error(parent, title, text):
    QMessageBox.critical(parent, title, text)


def ask_yes_no(parent, title, text, default_no=False, warning=False):
    box = QMessageBox(QMessageBox.Warning if warning else QMessageBox.Question, title, text,
                      QMessageBox.Yes | QMessageBox.No, parent)
    box.button(QMessageBox.Yes).setText("Có")
    box.button(QMessageBox.No).setText("Không")
    box.setDefaultButton(QMessageBox.No if default_no else QMessageBox.Yes)
    return box.exec() == QMessageBox.Yes


def ask_yes_no_cancel(parent, title, text):
    """True / False / None (Hủy)."""
    box = QMessageBox(QMessageBox.Warning, title, text,
                      QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, parent)
    box.button(QMessageBox.Yes).setText("Có")
    box.button(QMessageBox.No).setText("Không")
    box.button(QMessageBox.Cancel).setText("Hủy")
    result = box.exec()
    return {QMessageBox.Yes: True, QMessageBox.No: False}.get(result)


def button(text, slot=None, kind="quiet", ic=None, small=False, tip=None):
    """kind: "quiet" (mặc định), "primary" (một nút chính mỗi màn), "danger" (xoá), "ghost" (không viền).
    ic: tên icon trong _ICONS."""
    btn = QPushButton(text)
    if kind != "quiet":
        btn.setProperty("kind", kind)
    if ic:
        color = {"primary": BG, "danger": ERROR}.get(kind, TEXT2)
        btn.setIcon(icon(ic, color))
        btn.setIconSize(QSize(16, 16))
    btn.setMinimumHeight(28 if small else 32)
    if small:
        btn.setStyleSheet("QPushButton { padding: 3px 10px; font-size: 9pt; }")
    if tip:
        btn.setToolTip(tip)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAutoDefault(False)   # Enter trong ô nhập của hộp thoại không được bấm nhầm nút
    if slot is not None:
        btn.clicked.connect(lambda _checked=False: slot())
    return btn


def keycap(keys, dark=False):
    """Phím tắt dạng phím bấm nhỏ (vd. "Ctrl ↵")."""
    lab = QLabel(keys)
    color, border = ("#555555", "rgba(0,0,0,0.18)") if dark else (HINT, "rgba(255,255,255,0.12)")
    lab.setStyleSheet(f"font-family: '{MONO}'; font-size: 8pt; color: {color}; border: 1px solid {border}; "
                      "border-radius: 4px; padding: 0 5px; background: transparent;")
    lab.setAttribute(Qt.WA_TransparentForMouseEvents)
    lab.setFixedHeight(18)
    lab.setAlignment(Qt.AlignCenter)
    return lab


def with_keycap(btn, keys):
    """Đặt keycap bên phải chữ trong nút (nút chính: keycap tối)."""
    text = btn.text()
    btn.setText("")
    lay = QHBoxLayout(btn)
    lay.setContentsMargins(14, 0, 10, 0)
    lay.setSpacing(10)
    title = QLabel(text)
    dark = btn.property("kind") == "primary"
    title.setStyleSheet(f"background: transparent; color: {BG if dark else TEXT}; font-weight: 500;")
    title.setAttribute(Qt.WA_TransparentForMouseEvents)
    lay.addWidget(title)
    lay.addWidget(keycap(keys, dark=dark))
    btn.setMinimumWidth(lay.sizeHint().width())
    btn._title = title
    return btn


def label(text="", color=MUTED, size=None, bold=False, wrap=False):
    lab = QLabel(text)
    css = f"color: {color};" + (f"font-size: {size}pt;" if size else "") + ("font-weight: 500;" if bold else "")
    lab.setStyleSheet(css)
    lab.setWordWrap(wrap)
    return lab


def section(text):
    """Nhãn nhóm: chữ thường, màu phụ (thay cho nhãn VIẾT HOA)."""
    return label(text, TEXT2, 9, True)


def set_label(lab, text, color=None):
    lab.setText(text)
    if color:
        css = re.sub(r"color:\s*[^;]+;", "", lab.styleSheet())
        lab.setStyleSheet(f"color: {color};" + css)


# ───────────────────────── vị trí cửa sổ ─────────────────────────

def restore_geometry(widget, key, width, height):
    """Đặt lại kích thước/vị trí đã lưu (khoá "qt_<key>" trong editor_config.json)."""
    saved = core.load_config().get(f"qt_{key}")
    if saved:
        try:
            if widget.restoreGeometry(QByteArray.fromBase64(saved.encode("ascii"))):
                return
        except Exception:
            pass
    widget.resize(width, height)


def save_geometry(widget, key):
    core.save_config({f"qt_{key}": bytes(widget.saveGeometry().toBase64()).decode("ascii")})


# ───────────────────────── thanh tìm kiếm ─────────────────────────

class FindBar(QWidget):
    """Tìm trong một QPlainTextEdit: chuỗi thường hoặc regex, Aa, ▲▼, nhớ vị trí:
    mở thì bắt đầu từ chỗ con trỏ/đoạn bôi đen, đóng thì bôi đen kết quả đang xem."""
    LIMIT = 5000

    def __init__(self, edit, parent=None):
        super().__init__(parent)
        self.edit = edit
        self.matches = []      # [(start, end)] vị trí trong tài liệu
        self.index = -1
        self.setObjectName("findbar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"QWidget#findbar {{ background: {RAISED}; border: 1px solid {LINE}; border-radius: 10px; }}"
                           "QWidget#findbar QLabel, QWidget#findbar QCheckBox { background: transparent; }")
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(8, 6, 8, 6)
        self.rows.setSpacing(6)
        row = self.row = QHBoxLayout()
        row.setSpacing(8)
        self.rows.addLayout(row)
        self.where = QLabel()
        self.where.setPixmap(icon("search", TEXT2).pixmap(16, 16))
        row.addWidget(self.where)
        self.entry = LineEdit()
        self.entry.setPlaceholderText("Tìm")
        self.entry.setStyleSheet(f"font-family: '{MONO}'; font-size: 10pt; background: {PANEL};")
        row.addWidget(self.entry, 1)
        self.regex = QCheckBox("Regex")
        self.case = QCheckBox("Aa")
        for box in (self.regex, self.case):
            box.setStyleSheet(f"color: {TEXT2};")
            box.toggled.connect(lambda _on: self.refresh(keep_position=True))
            row.addWidget(box)
        self.status = label("", MUTED, 9)
        self.status.setStyleSheet(mono_css(9))
        self.status.setMinimumWidth(80)
        self.status.setAlignment(Qt.AlignCenter)
        row.addWidget(self.status)
        for text, slot, tip in (("▲", lambda: self.step(-1), "Kết quả trước (Shift+Enter)"),
                                ("▼", lambda: self.step(1), "Kết quả sau (Enter)")):
            row.addWidget(button(text, slot, "ghost", small=True, tip=tip))
        self.close_btn = button("", self.close_bar, "ghost", ic="x", small=True, tip="Đóng (Esc)")
        row.addWidget(self.close_btn)

        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self.refresh)
        self._edit_timer = QTimer(self, singleShot=True, interval=300)
        self._edit_timer.timeout.connect(lambda: self.refresh(keep_position=True))
        self.entry.textChanged.connect(lambda _t: self._timer.start())
        self.entry.returnPressed.connect(lambda: self.step(1))
        QShortcut(QKeySequence("Shift+Return"), self.entry, lambda: self.step(-1), context=Qt.WidgetShortcut)
        QShortcut(QKeySequence("Escape"), self.entry, self.close_bar, context=Qt.WidgetShortcut)
        self.edit = None
        self.set_edit(edit)
        self.hide()

    def set_edit(self, edit):
        """Đổi ô văn bản đang tìm (xoá tô sáng ở ô cũ)."""
        if edit is self.edit:
            return
        if self.edit is not None:
            self.edit.setExtraSelections([])
            self.edit.textChanged.disconnect(self._on_edit_changed)
        self.edit = edit
        self.matches, self.index = [], -1
        edit.textChanged.connect(self._on_edit_changed)

    def pattern(self):
        """Regex đang tìm (None nếu ô trống); ném re.error nếu regex sai."""
        query = self.entry.text()
        if not query:
            return None
        return core.store.compile_search(query, regex=self.regex.isChecked(), match_case=self.case.isChecked())

    def current(self):
        return self.matches[self.index] if 0 <= self.index < len(self.matches) else None

    def _on_edit_changed(self):
        if self.isVisible() and self.entry.text():
            self._edit_timer.start()   # nội dung đổi: tìm lại, giữ gần kết quả đang xem

    def open_bar(self):
        cursor = self.edit.textCursor()
        picked = selected_text(self.edit)
        self.show()
        if picked and "\n" not in picked:
            cursor.setPosition(cursor.selectionStart())   # bắt đầu từ chính chỗ đang bôi đen
            self.edit.setTextCursor(cursor)
            self.entry.blockSignals(True)
            self.entry.setText(re.escape(picked) if self.regex.isChecked() else picked)
            self.entry.blockSignals(False)
        self.entry.setFocus()
        self.entry.selectAll()
        self.refresh()

    def close_bar(self):
        current = self.matches[self.index] if 0 <= self.index < len(self.matches) else None
        self.hide()
        self.matches, self.index = [], -1
        self.edit.setExtraSelections([])
        self.edit.setFocus()
        if current:   # giữ vị trí vừa tìm được: bôi đen để sửa/xoá ngay, mở lại tìm tiếp từ đây
            cursor = self.edit.textCursor()
            cursor.setPosition(current[0])
            cursor.setPosition(current[1], QTextCursor.KeepAnchor)
            self.edit.setTextCursor(cursor)
            self.edit.ensureCursorVisible()

    def refresh(self, keep_position=False, anchor=None):
        self._timer.stop()
        previous = self.matches[self.index][0] if keep_position and 0 <= self.index < len(self.matches) else None
        self.matches, self.index = [], -1
        try:
            pattern = self.pattern()
        except re.error:
            self.edit.setExtraSelections([])
            set_label(self.status, "Regex lỗi", ERROR)
            return
        if pattern is None:
            self.edit.setExtraSelections([])
            set_label(self.status, "", MUTED)
            return
        text = raw_text(self.edit)
        pos = qt_offsets(text)
        for match in pattern.finditer(text):
            if match.start() == match.end():
                continue   # regex khớp rỗng (vd. "a*") thì bỏ
            self.matches.append((pos(match.start()), pos(match.end())))
            if len(self.matches) >= self.LIMIT:
                break
        if not self.matches:
            self.edit.setExtraSelections([])
            set_label(self.status, "Không thấy", ERROR)
            return
        # Bắt đầu từ kết quả gần con trỏ (hoặc vị trí cũ khi nội dung vừa đổi).
        if anchor is None:
            anchor = previous if previous is not None else self.edit.textCursor().selectionStart()
        self.index = next((i for i, (start, _end) in enumerate(self.matches) if start >= anchor), 0)
        self._show_current(move_cursor=not keep_position)

    def step(self, direction):
        if not self.isVisible():
            self.open_bar()
            return
        if not self.matches:
            self.refresh()
            if not self.matches:
                return
        else:
            self.index = (self.index + direction) % len(self.matches)
        self._show_current()

    def _show_current(self, move_cursor=True):
        doc = self.edit.document()
        selections = []
        for i, (start, end) in enumerate(self.matches):
            sel = QTextEdit.ExtraSelection()
            sel.cursor = QTextCursor(doc)
            sel.cursor.setPosition(start)
            sel.cursor.setPosition(end, QTextCursor.KeepAnchor)
            current = i == self.index
            sel.format.setBackground(QColor(ACCENT if current else "#4a2a23"))
            sel.format.setForeground(QColor("#ffffff" if current else "#f3d2c8"))
            selections.append(sel)
        self.edit.setExtraSelections(selections)
        start, _end = self.matches[self.index]
        if move_cursor:
            cursor = self.edit.textCursor()
            cursor.setPosition(start)
            self.edit.setTextCursor(cursor)
            self.edit.ensureCursorVisible()
        more = "+" if len(self.matches) >= self.LIMIT else ""
        set_label(self.status, f"{self.index + 1}/{len(self.matches)}{more}", TEXT)
