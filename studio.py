"""Story Studio: dịch truyện (builder.py) và biên tập thư viện (editor.py) trong một cửa sổ (Qt/PySide6).

Chạy: python studio.py   (hoặc pythonw studio.py để không hiện cửa sổ console)
builder.py và editor.py vẫn chạy riêng được.
"""
import os
import sys
import time

# pythonw không có console: sys.stdout/stderr là None, thư viện nào in ra (thanh tải
# model, print lỗi) sẽ hỏng. Ghi tất cả vào studio.log cạnh file này để còn xem lỗi.
if sys.stdout is None or sys.stderr is None:
    _here = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    _log = open(os.path.join(_here, "studio.log"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

import builder
import editor_core
import editor
import r2_store
import translator_core as core
from qt_widgets import (BG, ERROR, HINT, LINE, OK_GREEN, SIDEBAR, TEXT, TEXT2, UiBridge, apply_theme, icon, keycap,
                        label, mono_css, restore_geometry, save_geometry, seal_pixmap)

PAGES = (("translate", "Dịch truyện", "languages"), ("library", "Thư viện", "library"))


class NavButton(QPushButton):
    """Một mục ở thanh bên: icon, tên, phím tắt; mục đang mở là một bậc bề mặt sáng hơn."""

    def __init__(self, text, ic, keys):
        super().__init__()
        self.setProperty("kind", "nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 0, 8, 0)
        lay.setSpacing(10)
        self._icon = QLabel()
        self._name = QLabel(text)
        self._ic = ic
        for w in (self._icon, self._name):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            w.setStyleSheet("background: transparent;")
        lay.addWidget(self._icon)
        lay.addWidget(self._name, 1)
        lay.addWidget(keycap(keys))
        self.toggled.connect(self._paint)
        self._paint(False)

    def _paint(self, on):
        color = TEXT if on else TEXT2
        self._icon.setPixmap(icon(self._ic, color).pixmap(16, 16))
        self._name.setStyleSheet(f"background: transparent; color: {color};")


class Sidebar(QFrame):
    def __init__(self, studio):
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(232)
        self.setStyleSheet(f"QFrame#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {LINE}; }}"
                           "QFrame#sidebar QLabel { background: transparent; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 16, 12, 12)
        lay.setSpacing(24)

        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 8, 0)
        brand.setSpacing(10)
        seal = QLabel()
        pixmap = seal_pixmap(56)
        pixmap.setDevicePixelRatio(2)
        seal.setPixmap(pixmap)
        brand.addWidget(seal)
        brand.addWidget(label("Story Studio", TEXT, 11, True), 1)
        lay.addLayout(brand)

        nav = QVBoxLayout()
        nav.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for index, (_key, text, ic) in enumerate(PAGES):
            btn = NavButton(text, ic, f"Ctrl {index + 1}")
            btn.clicked.connect(lambda _c=False, i=index: studio.show_page(i))
            self.group.addButton(btn, index)
            self.buttons.append(btn)
            nav.addWidget(btn)
        lay.addLayout(nav)
        lay.addStretch(1)

        footer = QFrame()
        footer.setObjectName("footer")
        footer.setStyleSheet(f"QFrame#footer {{ background: transparent; border-top: 1px solid {LINE}; }}")
        fl = QVBoxLayout(footer)
        fl.setContentsMargins(8, 12, 8, 0)
        fl.setSpacing(8)
        sync = QPushButton()
        sync.setProperty("kind", "nav")
        sync.setCursor(Qt.PointingHandCursor)
        sync.setFixedHeight(28)
        sync.setToolTip("Cloudflare R2 — bấm để mở khoá API, đồng bộ, tải truyện về")
        sync.clicked.connect(lambda: builder.R2Dialog(studio.translator).exec())
        sl = QHBoxLayout(sync)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(8)
        self.sync_dot = QLabel()
        self.sync_dot.setFixedSize(8, 8)
        self.sync_text = label("R2", TEXT2, 9)
        self.sync_time = label("", HINT, 9)
        self.sync_time.setStyleSheet(mono_css(9))
        for w in (self.sync_dot, self.sync_text, self.sync_time):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        sl.addWidget(self.sync_dot)
        sl.addWidget(self.sync_text, 1)
        sl.addWidget(self.sync_time)
        fl.addWidget(sync)
        names = QHBoxLayout()
        names.addWidget(label("name.cfg", HINT, 9), 1)
        self.names_count = label("", HINT, 9)
        self.names_count.setStyleSheet(mono_css(9))
        names.addWidget(self.names_count)
        fl.addLayout(names)
        lay.addWidget(footer)
        self.set_sync(None, "R2")

    def set_sync(self, ok, text, when=None):
        """Chấm trạng thái R2: xanh = đã đồng bộ, đỏ = lỗi, xám = chưa có tin."""
        color = {True: OK_GREEN, False: ERROR}.get(ok, "#5c5c5c")
        self.sync_dot.setStyleSheet(f"background: {color}; border-radius: 4px;")
        self.sync_text.setText(text)
        self.sync_time.setText(when or "")


class StoryStudio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Story Studio")
        restore_geometry(self, "studio_main", 1300, 800)
        self.setMinimumSize(1040, 680)
        self.translator = builder.TranslatorWindow(embedded=True)
        self.editor = editor.EditorWindow(embedded=True)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.translator)
        self.stack.addWidget(self.editor)
        self.sidebar = Sidebar(self)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.sidebar)
        lay.addWidget(self.stack, 1)
        for i in range(len(PAGES)):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, lambda i=i: self.show_page(i))

        self.bridge = UiBridge(self)
        self._last_sync = None
        r2_store.add_listener(lambda message, ok: self.bridge.call(self._on_sync, message, ok))
        self._tick = QTimer(self, interval=30000)
        self._tick.timeout.connect(self._refresh_footer)
        self._tick.start()
        self._names_stamp = None
        self._refresh_footer()

        self._catalog_stamp = self._catalog_mtime()
        start = core.load_config().get("studio_tab", "translate")
        self.show_page(next((i for i, (key, _t, _i) in enumerate(PAGES) if key == start), 0))

    # ── trang ──

    def show_page(self, index):
        key, text, _ic = PAGES[index]
        self.stack.setCurrentIndex(index)
        self.sidebar.buttons[index].setChecked(True)
        self.setWindowTitle(f"Story Studio — {text}")
        core.save_config({"studio_tab": key})
        if key == "library":
            # Trang Dịch có thể vừa lưu truyện/chương vào thư viện: nạp lại danh mục.
            stamp = self._catalog_mtime()
            if stamp != self._catalog_stamp:
                self._catalog_stamp = stamp
                self.editor.load_story_list()
                if self.editor.story_combo.is_valid():
                    self.editor.on_story_selected()
        self._refresh_footer()

    def _catalog_mtime(self):
        try:
            return os.path.getmtime(editor_core.CATALOG_PATH)
        except OSError:
            return None

    # ── chân thanh bên: R2 + name.cfg ──

    def _on_sync(self, message, ok):
        self._last_sync = (ok, time.time())
        self.sidebar.sync_text.setToolTip(message)
        self._refresh_footer()

    def _refresh_footer(self):
        if self._last_sync is None:
            configured = bool(r2_store.load_credentials())
            self.sidebar.set_sync(None, "R2 đang chờ" if configured else "R2 chưa có khoá")
        else:
            ok, stamp = self._last_sync
            minutes = int((time.time() - stamp) // 60)
            when = "vừa xong" if minutes < 1 else f"{minutes} phút"
            self.sidebar.set_sync(ok, "R2 đã đồng bộ" if ok else "R2 lỗi đồng bộ", when)
        try:
            stamp = os.path.getmtime(core.name_cfg_path())
        except OSError:
            stamp = None
        if stamp != self._names_stamp:
            self._names_stamp = stamp
            count = len(self.translator.load_name_config())
            self.sidebar.names_count.setText(f"{count:,} tên".replace(",", "."))

    # ── đóng ──

    def closeEvent(self, event):
        # Hỏi chương chưa lưu trước: huỷ ở đây thì chưa động gì tới bản đang dịch.
        if self.editor.is_dirty():
            self.show_page(1)
        if not self.editor.can_close():
            event.ignore()
            return
        if not self.translator.can_close():
            self.show_page(0)
            event.ignore()
            return
        save_geometry(self, "studio_main")
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Story Studio")
    apply_theme(app)
    window = StoryStudio()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
