"""Интерфейс в стиле Telegram: список чатов слева, переписка справа."""
import datetime
import html
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, QSize, Signal, QTimer, QUrl, QRectF
from PySide6.QtGui import QImage, QPixmap, QPainter, QPainterPath, QColor, QFontMetrics
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QPlainTextEdit, QDialog, QTabWidget, QFormLayout, QLineEdit, QComboBox,
                               QDoubleSpinBox, QSpinBox, QCheckBox, QDialogButtonBox, QFrame, QFileDialog,
                               QStackedWidget, QButtonGroup, QToolButton, QGridLayout, QMessageBox)

import appearance as ap
from appearance import tr
import config
from brain import is_image
from pet import draw_tanuki, SPRITES_DIR, OUTFITS, STATES, tanuki_icon

ATT_DIR = config.APP_DIR / "attachments"
ATT_DIR.mkdir(exist_ok=True)

MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

STYLE = """
* { font-family: 'Segoe UI', 'Inter', 'Noto Sans', sans-serif; }
#Root, QDialog, #OutfitGrid, #RPPage, QDialog QScrollArea { background: #1a1512; }
QLabel { color: #f3e6cc; }
QComboBox QAbstractItemView { background: #2b2420; color: #f3e6cc; selection-background-color: #e0913f; selection-color: #1f1a17; }
QTabWidget::pane, QTabWidget > QStackedWidget { background: #1a1512; }
#Sidebar { background: #211b17; border-right: 1px solid #2e2520; }
#Search { background: #2b2420; border: none; border-radius: 16px; padding: 7px 12px; color: #f3e6cc; font-size: 13px; }
#ChatItem { background: transparent; border-radius: 10px; }
#ChatItem:hover { background: #2b231e; }
#ChatItem[selected="true"] { background: rgba(224, 145, 63, 60); }
#ItemName { font-weight: 700; font-size: 14px; }
#ItemTime { color: #8f7f6e; font-size: 11px; }
#ItemPreview { color: #a89580; font-size: 12px; }
#ItemPreview[typing="true"] { color: #e0913f; }
#Badge { background: #e0913f; color: #1f1a17; border-radius: 9px; padding: 1px 7px; font-size: 11px; font-weight: 700; }
#ChatHeader { background: #211b17; border-bottom: 1px solid #2e2520; }
#HeaderName { font-size: 15px; font-weight: 700; }
#InputArea { background: #211b17; border-top: 1px solid #2e2520; }
QScrollArea, #Msgs { background: #1a1512; border: none; }
#BubbleUser { background: #e0913f; border-radius: 14px; border-bottom-right-radius: 4px; }
#BubbleUser QLabel { color: #1f1a17; font-size: 14px; }
#BubbleBot { background: #2f2722; border: 1px solid #3d322b; border-radius: 14px; border-bottom-left-radius: 4px; }
#BubbleBot QLabel { color: #f3e6cc; font-size: 14px; }
#BubbleRp { background: #2c2336; border: 1px solid #45375c; border-radius: 14px; border-bottom-left-radius: 4px; }
#BubbleRp QLabel { color: #f1e8ff; font-size: 14px; }
#BubbleUser QLabel#Time { color: #6b4517; font-size: 10px; }
#BubbleBot QLabel#Time, #BubbleRp QLabel#Time { color: #8f7f6e; font-size: 10px; }
#Service { background: rgba(0, 0, 0, 90); color: #cbb89f; border-radius: 10px; padding: 3px 10px; font-size: 11px; }
#ServiceErr { background: #4a1f22; color: #ffb3b3; border-radius: 10px; padding: 5px 10px; font-size: 12px; }
QPushButton#Swipe { background: transparent; color: #cbb89f; padding: 0px 5px; font-size: 13px; border: none; }
QPushButton#Swipe:hover { color: #ffffff; }
QPushButton#Swipe:disabled { color: #5b4e44; }
QPlainTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox {
    background: #2b2420; color: #f3e6cc; border: 1px solid #4a3b30; border-radius: 10px; padding: 6px;
    selection-background-color: #e0913f; font-size: 13px; }
QPlainTextEdit:focus, QLineEdit:focus { border: 1px solid #e0913f; }
QPushButton { background: #3a2f28; color: #f3e6cc; border: none; border-radius: 10px; padding: 8px 12px; font-size: 13px; }
QPushButton:hover { background: #4a3c33; }
#Send { background: #e0913f; color: #1f1a17; font-weight: 700; font-size: 16px; }
#Send:hover { background: #f0a35a; }
#Stop { background: #c0453a; color: white; font-weight: 700; font-size: 16px; }
#Stop:hover { background: #d4574b; }
#Chip { background: #3a2f28; border: 1px solid #e0913f; border-radius: 12px; padding: 4px 10px; font-size: 12px; }
QCheckBox { color: #f3e6cc; }
QTabWidget::pane { border: 1px solid #4a3b30; border-radius: 10px; }
QTabBar::tab { background: #2b2420; color: #cbb89f; padding: 8px 14px; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: #e0913f; color: #1f1a17; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #4a3b30; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


# ---------------------------------------------------------------- вспомогательное
def fmt_time(ts) -> str:
    return datetime.datetime.fromtimestamp(ts).strftime("%H:%M") if ts else ""


def fmt_day(ts) -> str:
    d = datetime.date.fromtimestamp(ts)
    today = datetime.date.today()
    if d == today:
        return tr("Сегодня")
    if d == today - datetime.timedelta(days=1):
        return tr("Вчера")
    s = f"{d.day} {tr(MONTHS[d.month - 1])}"
    return s if d.year == today.year else f"{s} {d.year}"


def fmt_short(ts) -> str:
    if not ts:
        return ""
    d = datetime.date.fromtimestamp(ts)
    days = (datetime.date.today() - d).days
    if days == 0:
        return fmt_time(ts)
    if 0 < days < 7:
        return tr(WEEKDAYS[d.weekday()])
    return d.strftime("%d.%m.%y")


def make_avatar(kind: str, size: int = 46) -> QPixmap:
    """Круглая аватарка: sprites/avatar_<kind>.png, sprites/avatar.png или нарисованный тануки."""
    bg = "#e0913f" if kind == "assistant" else "#8a4fd1"
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addEllipse(QRectF(0, 0, size, size))
    p.setClipPath(clip)
    p.fillRect(0, 0, size, size, QColor(bg))
    custom = None
    for name in (f"avatar_{kind}.png", "avatar.png"):
        f = SPRITES_DIR / name
        if f.exists():
            custom = QPixmap(str(f))
            break
    if custom is not None and not custom.isNull():
        sc = custom.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        p.drawPixmap(int((size - sc.width()) / 2), int((size - sc.height()) / 2), sc)
    else:
        k = size / 84.0
        p.translate(size / 2 - 70 * k, size / 2 - 60 * k)
        p.scale(k, k)
        draw_tanuki(p, 0.0, "idle")
    p.end()
    return pm


def md_to_html(text: str) -> str:
    emphasis, link = ("#65432d", "#58340d") if ap.theme == "light" else ("#c9a77c", "#f0a95b")
    parts = text.split("```")
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            first, _, rest = part.partition("\n")
            body = rest if re.fullmatch(r"[\w+#.-]*", first.strip()) else part
            out.append("<pre style='background:#15110f;color:#e8d9bf;padding:8px;"
                       f"font-family:Consolas,monospace;font-size:12px;'>{html.escape(body.strip())}</pre>")
        else:
            s = html.escape(part)
            s = re.sub(r"`([^`]+)`", r"<code style='background:#15110f;color:#ffd59a;'>\1</code>", s)
            s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
            s = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])", rf"<i style='color:{emphasis}'>\1</i>", s)
            s = re.sub(r"(?<!['\"])(https?://[^\s<]+)", rf"<a style='color:{link}' href='\1'>\1</a>", s)
            s = re.sub(r"(?m)^#{1,6} (.+)$", r"<b>\1</b>", s)
            out.append(s.replace("\n", "<br>"))
    return "".join(out)


def thumb_html(path, max_w: int = 220) -> str:
    img = QImage(str(path))
    if img.isNull():
        return f"🖼 {html.escape(Path(path).name)}<br>"
    w = min(max_w, img.width())
    h = int(img.height() * w / max(1, img.width()))
    return f"<img src='{QUrl.fromLocalFile(str(path)).toString()}' width='{w}' height='{h}'><br>"


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


# ---------------------------------------------------------------- виджеты
class InputBox(QPlainTextEdit):
    submit = Signal()
    image_pasted = Signal(QImage)
    files_dropped = Signal(object)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.submit.emit()
            return
        super().keyPressEvent(e)

    def canInsertFromMimeData(self, src):
        return src.hasImage() or src.hasUrls() or super().canInsertFromMimeData(src)

    def insertFromMimeData(self, src):
        if src.hasUrls():
            files = [u.toLocalFile() for u in src.urls() if u.isLocalFile()]
            if files:
                self.files_dropped.emit(files)
                return
        if src.hasImage():
            img = QImage(src.imageData())
            if not img.isNull():
                self.image_pasted.emit(img)
                return
        super().insertFromMimeData(src)


class Bubble(QFrame):
    """Пузырь сообщения со временем и (в РП) кнопками ◀ 1/3 ▶ 🔄."""
    prev_clicked = Signal()
    next_clicked = Signal()
    regen_clicked = Signal()

    def __init__(self, role, text="", ts=None, attachments=None, rp=False):
        super().__init__()
        self.role = role
        self.setObjectName("BubbleUser" if role == "user" else ("BubbleRp" if rp else "BubbleBot"))
        self.setAttribute(Qt.WA_StyledBackground)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 5)
        v.setSpacing(2)
        self.lbl = QLabel()
        self.lbl.setTextFormat(Qt.RichText)
        self.lbl.setWordWrap(True)
        self.lbl.setOpenExternalLinks(True)
        self.lbl.setTextInteractionFlags(Qt.TextBrowserInteraction)
        v.addWidget(self.lbl)

        row = QHBoxLayout()
        row.setSpacing(2)
        self.ctrl = QWidget()
        cl = QHBoxLayout(self.ctrl)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        self.btn_prev = QPushButton("◀", objectName="Swipe", toolTip=tr("Предыдущий вариант"))
        self.counter = QLabel("", objectName="Time")
        self.btn_next = QPushButton("▶", objectName="Swipe", toolTip=tr("Следующий вариант"))
        self.btn_regen = QPushButton("🔄", objectName="Swipe", toolTip=tr("Перегенерировать ответ"))
        self.btn_prev.clicked.connect(lambda: self.prev_clicked.emit())
        self.btn_next.clicked.connect(lambda: self.next_clicked.emit())
        self.btn_regen.clicked.connect(lambda: self.regen_clicked.emit())
        for w in (self.btn_prev, self.counter, self.btn_next, self.btn_regen):
            cl.addWidget(w)
        for b in (self.btn_prev, self.btn_next, self.btn_regen):
            b.setCursor(Qt.PointingHandCursor)
        self.ctrl.hide()
        row.addWidget(self.ctrl)
        row.addStretch()
        self.time_lbl = QLabel(fmt_time(ts) + ("  ✓✓" if role == "user" and ts else ""), objectName="Time")
        row.addWidget(self.time_lbl)
        v.addLayout(row)
        self.set_text(text, attachments)

    def set_text(self, text, attachments=None):
        self.current_text = text, attachments
        body = ""
        for p in attachments or []:
            body += thumb_html(p) if is_image(p) else f"📄 {html.escape(Path(p).name)}<br>"
        body += md_to_html(text) if text else ("" if body else "<i>…</i>")
        self.lbl.setText(body)

    def set_controls(self, idx, total, can_regen):
        many = total > 1
        if not many and not can_regen:
            self.ctrl.hide()
            return
        for w in (self.btn_prev, self.counter, self.btn_next):
            w.setVisible(many)
        self.counter.setText(f" {idx + 1}/{total} ")
        self.btn_prev.setEnabled(idx > 0)
        self.btn_next.setEnabled(idx < total - 1)
        self.btn_regen.setVisible(can_regen)
        self.ctrl.show()

    def hide_controls(self):
        self.ctrl.hide()


class ChatItem(QFrame):
    """Строка в списке чатов (аватар, имя, время, последнее сообщение, счётчик)."""
    clicked = Signal(str)

    def __init__(self, cid, title, avatar: QPixmap):
        super().__init__(objectName="ChatItem")
        self.cid, self.title = cid, title
        self.setAttribute(Qt.WA_StyledBackground)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(64)
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 6, 10, 6)
        h.setSpacing(10)
        av = QLabel()
        av.setPixmap(avatar)
        av.setFixedSize(avatar.width(), avatar.height())
        col = QVBoxLayout()
        col.setSpacing(2)
        top = QHBoxLayout()
        self.name = QLabel(title, objectName="ItemName")
        self.time = QLabel("", objectName="ItemTime")
        top.addWidget(self.name)
        top.addStretch()
        top.addWidget(self.time)
        bot = QHBoxLayout()
        self.preview = QLabel("", objectName="ItemPreview")
        self.preview.setTextFormat(Qt.PlainText)
        self.badge = QLabel("", objectName="Badge")
        self.badge.hide()
        bot.addWidget(self.preview, 1)
        bot.addWidget(self.badge)
        col.addLayout(top)
        col.addLayout(bot)
        h.addWidget(av)
        h.addLayout(col, 1)
        for w in (av, self.name, self.time, self.preview, self.badge):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.cid)

    def set_selected(self, on: bool):
        self.setProperty("selected", bool(on))
        repolish(self)

    def update_info(self, preview, ts, from_user, unread, typing):
        if typing:
            text = tr("печатает…")
        else:
            text = (tr("Вы: ") if from_user else "") + (preview or "")
        fm = QFontMetrics(self.preview.font())
        self.preview.setText(fm.elidedText(text, Qt.ElideRight, 165))
        self.preview.setProperty("typing", bool(typing))
        repolish(self.preview)
        self.time.setText(("✓✓ " if from_user and ts else "") + fmt_short(ts))
        if unread:
            self.badge.setText(str(unread))
            self.badge.show()
        else:
            self.badge.hide()


class ChatView(QWidget):
    """Один чат: шапка, переписка, поле ввода с кнопкой отправить/стоп."""
    send = Signal(str, object)
    stop = Signal()
    regen = Signal()
    variant = Signal(int)
    clear = Signal()
    settings = Signal()

    def __init__(self, session, avatar: QPixmap):
        super().__init__()
        self.session = session
        self.cid = session.cid
        self.rp = self.cid == "rp"
        self.busy = False
        self.activity = None
        self.attachments = []
        self.bubbles = []           # (msg, bubble, row)
        self.shown = set()          # id() уже показанных сообщений
        self.last_day = None
        self.stream_row = None
        self.stream_bubble = None
        self.hidden_row = None
        self.pending = None
        self.setAcceptDrops(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame(objectName="ChatHeader")
        header.setAttribute(Qt.WA_StyledBackground)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(14, 8, 10, 8)
        av = QLabel()
        av.setPixmap(avatar)
        av.setFixedSize(avatar.width(), avatar.height())
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(QLabel(session.title, objectName="HeaderName"))
        self.status = QLabel(tr("в сети"))
        col.addWidget(self.status)
        hl.addWidget(av)
        hl.addSpacing(8)
        hl.addLayout(col)
        hl.addStretch()
        clear_btn = QPushButton("🧹", toolTip=tr("Очистить этот чат"))
        clear_btn.clicked.connect(lambda: self.clear.emit())
        set_btn = QPushButton("⚙", toolTip=tr("Настройки"))
        set_btn.clicked.connect(lambda: self.settings.emit())
        hl.addWidget(clear_btn)
        hl.addWidget(set_btn)
        root.addWidget(header)

        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.msgs = QWidget(objectName="Msgs")
        self.msgs.setAttribute(Qt.WA_StyledBackground)
        self.msgs_layout = QVBoxLayout(self.msgs)
        self.msgs_layout.setContentsMargins(14, 10, 14, 10)
        self.msgs_layout.setSpacing(6)
        self.msgs_layout.addStretch()       # сообщения прижаты к низу, как в Telegram
        self.scroll.setWidget(self.msgs)
        root.addWidget(self.scroll, 1)

        area = QFrame(objectName="InputArea")
        area.setAttribute(Qt.WA_StyledBackground)
        av_l = QVBoxLayout(area)
        av_l.setContentsMargins(10, 8, 10, 8)
        self.att_bar = QWidget()
        self.att_layout = QHBoxLayout(self.att_bar)
        self.att_layout.setContentsMargins(0, 0, 0, 0)
        self.att_bar.hide()
        av_l.addWidget(self.att_bar)
        row = QHBoxLayout()
        attach_btn = QPushButton("📎", toolTip=tr("Прикрепить файл или фото"))
        attach_btn.setFixedSize(42, 56)
        attach_btn.clicked.connect(self._pick_files)
        hint = tr("Напишите сообщение…") if not self.rp else tr("Ваше действие или реплика…  (*действие* в звёздочках)")
        self.input = InputBox(placeholderText=hint)
        self.input.setFixedHeight(56)
        self.input.submit.connect(self._send)
        self.input.image_pasted.connect(self._paste_image)
        self.input.files_dropped.connect(self.add_files)
        self.send_btn = QPushButton("➤", objectName="Send", toolTip=tr("Отправить"))
        self.send_btn.setFixedSize(52, 56)
        self.send_btn.clicked.connect(self._on_send_btn)
        row.addWidget(attach_btn)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        av_l.addLayout(row)
        root.addWidget(area)

        self.flush_timer = QTimer(self)
        self.flush_timer.setSingleShot(True)
        self.flush_timer.setInterval(50)
        self.flush_timer.timeout.connect(self._flush)
        self.render_all()

    # ---------- состояние ----------
    def set_status(self, text: str, active: bool):
        self.status.setText(text)
        self.status.setStyleSheet(ap.style("color:#e0913f;font-size:11px;" if active else "color:#a89580;font-size:11px;"))

    def set_busy(self, busy: bool):
        self.busy = busy
        if busy:
            self.send_btn.setText("■")
            self.send_btn.setObjectName("Stop")
            self.send_btn.setToolTip(tr("Остановить ответ"))
        else:
            self.send_btn.setText("➤")
            self.send_btn.setObjectName("Send")
            self.send_btn.setToolTip(tr("Отправить"))
            self.activity = None
        repolish(self.send_btn)
        self.update_controls()

    def _on_send_btn(self):
        if self.busy:
            self.stop.emit()
        else:
            self._send()

    def _send(self):
        if self.busy:
            return
        text = self.input.toPlainText().strip()
        if not text and not self.attachments:
            return
        atts = list(self.attachments)
        self.input.clear()
        self.attachments = []
        self._refresh_attachments()
        self.send.emit(text, atts)

    # ---------- вложения ----------
    def add_files(self, files):
        for f in files:
            if f and Path(f).is_file() and f not in self.attachments:
                self.attachments.append(f)
        self._refresh_attachments()

    def _pick_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, tr("Прикрепить файлы"), str(Path.home()))
        self.add_files(files)

    def _paste_image(self, img: QImage):
        path = ATT_DIR / f"paste_{int(time.time() * 1000)}.png"
        img.save(str(path), "PNG")
        self.add_files([str(path)])

    def _remove_attachment(self, path):
        if path in self.attachments:
            self.attachments.remove(path)
        self._refresh_attachments()

    def _refresh_attachments(self):
        while self.att_layout.count():
            item = self.att_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for p in self.attachments:
            name = Path(p).name
            if len(name) > 22:
                name = name[:19] + "…"
            chip = QPushButton(f"{'🖼' if is_image(p) else '📄'} {name}  ✕", objectName="Chip", toolTip=p)
            chip.clicked.connect(lambda _=False, p=p: self._remove_attachment(p))
            self.att_layout.addWidget(chip)
        self.att_layout.addStretch()
        self.att_bar.setVisible(bool(self.attachments))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        if md.hasUrls():
            self.add_files([u.toLocalFile() for u in md.urls() if u.isLocalFile()])
        elif md.hasImage():
            self._paste_image(QImage(md.imageData()))
        e.acceptProposedAction()

    # ---------- сообщения ----------
    def _bubble_w(self) -> int:
        return max(260, int(self.scroll.viewport().width() * 0.75))

    def _insert(self, w):
        if self.stream_row is not None:
            self.msgs_layout.insertWidget(self.msgs_layout.indexOf(self.stream_row), w)
        else:
            self.msgs_layout.addWidget(w)

    def _service(self, text: str, err: bool = False) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        lbl = QLabel(text, objectName="ServiceErr" if err else "Service")
        lbl.setTextFormat(Qt.PlainText)
        lbl.setWordWrap(True)
        lbl.setMaximumWidth(520)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        h.addStretch()
        h.addWidget(lbl)
        h.addStretch()
        return w

    def _row(self, bubble: Bubble, right: bool) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        bubble.setMaximumWidth(self._bubble_w())
        if right:
            h.addStretch()
            h.addWidget(bubble)
        else:
            h.addWidget(bubble)
            h.addStretch()
        return w

    def add_message(self, m: dict, scroll: bool = True):
        self.shown.add(id(m))
        ts = m.get("ts")
        if ts:
            day = datetime.date.fromtimestamp(ts)
            if day != self.last_day:
                self.last_day = day
                separator = self._service(fmt_day(ts))
                separator.findChild(QLabel).setProperty("dayStamp", ts)
                self._insert(separator)
        role = m["role"]
        if role == "log":
            self._insert(self._service("🔧 " + str(m.get("content", ""))[:150]))
        elif role in ("user", "assistant"):
            if role == "user":
                b = Bubble(role, m.get("text", m["content"]), ts, m.get("attachments"), rp=self.rp)
            else:
                b = Bubble(role, m["content"], ts, rp=self.rp)
            b.prev_clicked.connect(lambda: self.variant.emit(-1))
            b.next_clicked.connect(lambda: self.variant.emit(1))
            b.regen_clicked.connect(lambda: self.regen.emit())
            row = self._row(b, role == "user")
            self._insert(row)
            self.bubbles.append((m, b, row))
        if scroll:
            self.scroll_bottom()

    def add_error(self, text: str):
        self._insert(self._service("⚠️ " + text, err=True))
        self.scroll_bottom()

    def clear_view(self):
        self.end_stream()
        while self.msgs_layout.count() > 1:
            item = self.msgs_layout.takeAt(1)
            if item.widget():
                item.widget().deleteLater()
        self.bubbles, self.shown, self.last_day = [], set(), None

    def render_all(self):
        self.clear_view()
        for m in self.session.messages[-150:]:
            self.add_message(m, scroll=False)
        self.update_controls()
        self.scroll_bottom()

    def sync(self):
        """Добавляет новые сообщения из истории и обновляет последний ответ (после перегенерации)."""
        for m in list(self.session.messages[-150:]):
            if id(m) not in self.shown:
                self.add_message(m, scroll=False)
        if self.bubbles:
            m, b, _ = self.bubbles[-1]
            if m["role"] == "assistant":
                b.set_text(m["content"])
        self.update_controls()
        self.scroll_bottom()

    def update_controls(self):
        for _, b, _ in self.bubbles:
            b.hide_controls()
        if not self.rp or not self.bubbles:
            return
        m, b, _ = self.bubbles[-1]
        if m["role"] != "assistant" or m is not self.session.last_assistant():
            return
        variants = m.get("variants") or [m["content"]]
        idx = m.get("idx", len(variants) - 1)
        b.set_controls(idx, len(variants), self.session.can_regenerate() and not self.busy)
        if self.busy:
            b.btn_prev.setEnabled(False)
            b.btn_next.setEnabled(False)

    def scroll_bottom(self):
        QTimer.singleShot(30, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w = self._bubble_w()
        for _, b, _ in self.bubbles:
            b.setMaximumWidth(w)
        if self.stream_bubble is not None:
            self.stream_bubble.setMaximumWidth(w)

    # ---------- потоковый ответ ----------
    def begin_stream(self, replace_last: bool = False):
        self.end_stream()
        if replace_last and self.bubbles and self.bubbles[-1][0]["role"] == "assistant":
            self.hidden_row = self.bubbles[-1][2]
            self.hidden_row.hide()
        self.stream_bubble = Bubble("assistant", "", time.time(), rp=self.rp)
        self.stream_row = self._row(self.stream_bubble, False)
        self.msgs_layout.addWidget(self.stream_row)
        self.scroll_bottom()

    def update_stream(self, text: str):
        self.pending = text
        if not self.flush_timer.isActive():
            self.flush_timer.start()

    def _flush(self):
        if self.stream_bubble is None or self.pending is None:
            return
        sb = self.scroll.verticalScrollBar()
        at_bottom = sb.value() >= sb.maximum() - 60
        self.stream_bubble.set_text(self.pending)
        if at_bottom:
            self.scroll_bottom()

    def end_stream(self):
        self.flush_timer.stop()
        self.pending = None
        if self.stream_row is not None:
            self.msgs_layout.removeWidget(self.stream_row)
            self.stream_row.deleteLater()
        self.stream_row = None
        self.stream_bubble = None
        if self.hidden_row is not None:
            self.hidden_row.show()
            self.hidden_row = None


class ChatWindow(QWidget):
    """Главное окно: список чатов + открытый чат."""
    send_requested = Signal(str, str, object)
    stop_requested = Signal(str)
    regen_requested = Signal(str)
    variant_requested = Signal(str, int)
    clear_requested = Signal(str)
    settings_requested = Signal()
    chat_opened = Signal(str)

    def __init__(self, cfg: dict, sessions: dict):
        super().__init__(None, Qt.Window)
        self.cfg = cfg
        self.sessions = sessions
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("Flint")
        self.resize(900, 640)
        self.setMinimumSize(660, 420)
        self.setStyleSheet(ap.style(STYLE))

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        side = QFrame(objectName="Sidebar")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(280)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(10, 10, 10, 10)
        sv.setSpacing(4)
        self.search = QLineEdit(placeholderText=tr("Поиск"), objectName="Search")
        self.search.textChanged.connect(self._filter)
        sv.addWidget(self.search)
        sv.addSpacing(6)
        self.items = {}
        for cid, s in sessions.items():
            item = ChatItem(cid, s.title, make_avatar(cid, 48))
            item.clicked.connect(self.select)
            sv.addWidget(item)
            self.items[cid] = item
        sv.addStretch()

        self.stack = QStackedWidget()
        self.views = {}
        for cid, s in sessions.items():
            v = ChatView(s, make_avatar(cid, 38))
            v.send.connect(lambda text, atts, c=cid: self.send_requested.emit(c, text, atts))
            v.stop.connect(lambda c=cid: self.stop_requested.emit(c))
            v.regen.connect(lambda c=cid: self.regen_requested.emit(c))
            v.variant.connect(lambda step, c=cid: self.variant_requested.emit(c, step))
            v.clear.connect(lambda c=cid: self.clear_requested.emit(c))
            v.settings.connect(lambda: self.settings_requested.emit())
            self.stack.addWidget(v)
            self.views[cid] = v

        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.current = None
        self.select("assistant")

    def apply_appearance(self):
        self.setStyleSheet(ap.style(STYLE))
        self.search.setPlaceholderText(tr("Поиск"))
        for cid, view in self.views.items():
            title = self.sessions[cid].title
            item = self.items[cid]
            item.title = title
            item.name.setText(title)
            view.findChild(QLabel, "HeaderName").setText(title)
            hint = "Ваше действие или реплика…  (*действие* в звёздочках)" if view.rp else "Напишите сообщение…"
            view.input.setPlaceholderText(tr(hint))
            for bubble in view.findChildren(Bubble):
                bubble.set_text(*bubble.current_text)
            for label in view.findChildren(QLabel, "Service"):
                stamp = label.property("dayStamp")
                if stamp:
                    label.setText(fmt_day(stamp))
            for button in view.findChildren(QPushButton):
                if button.toolTip():
                    button.setToolTip(ap.translate_existing(button.toolTip()))
        self._filter(self.search.text())
        self.refresh_all()

    def select(self, cid: str):
        if cid not in self.views:
            return
        self.current = cid
        self.stack.setCurrentWidget(self.views[cid])
        for c, item in self.items.items():
            item.set_selected(c == cid)
        self.views[cid].input.setFocus()
        self.chat_opened.emit(cid)

    def is_viewing(self, cid: str) -> bool:
        return self.isVisible() and not self.isMinimized() and self.current == cid

    def refresh_item(self, cid: str):
        s = self.sessions[cid]
        preview, ts, from_user = s.preview()
        self.items[cid].update_info(preview, ts, from_user, s.unread, self.views[cid].busy)

    def refresh_all(self):
        for cid in self.items:
            self.refresh_item(cid)

    def _filter(self, text: str):
        t = text.strip().lower()
        for item in self.items.values():
            item.setVisible(not t or t in item.title.lower())


class OutfitPreview(QWidget):
    def __init__(self, key):
        super().__init__()
        self.key = key
        self.pose = "idle"
        self.setMinimumSize(194, 245)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.update)
        self.clock.start(40)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = min(self.width() / 140, self.height() / 170)
        p.translate((self.width() - 140 * scale) / 2, (self.height() - 170 * scale) / 2)
        p.scale(scale, scale)
        t = time.monotonic()
        draw_tanuki(p, t, self.pose, t % 4 < .13, self.key)
        p.end()


class AppearanceControls(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("Язык / Language"))
        self.language = QComboBox()
        self.language.addItem("Русский", "ru")
        self.language.addItem("English", "en")
        self.language.setCurrentIndex(self.language.findData(ap.language))
        row.addWidget(self.language, 1)
        row.addSpacing(12)
        self.caption = QLabel()
        row.addWidget(self.caption)
        self.theme = QComboBox()
        self.theme.addItem("", "dark")
        self.theme.addItem("", "light")
        self.theme.setCurrentIndex(self.theme.findData(ap.theme))
        row.addWidget(self.theme, 1)
        self.language.currentIndexChanged.connect(self.refresh)
        self.theme.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        lang = self.language.currentData()
        self.caption.setText(tr("Тема", lang))
        self.theme.setItemText(0, tr("Ночная", lang))
        self.theme.setItemText(1, tr("Светлая", lang))
        self.changed.emit()

    def values(self):
        return {"language": self.language.currentData(), "theme": self.theme.currentData()}


class AppearanceDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(tanuki_icon())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)
        self.options = AppearanceControls()
        layout.addWidget(self.options)
        self.start = QPushButton(objectName="Send")
        self.start.clicked.connect(self.accept)
        layout.addWidget(self.start)
        self.options.changed.connect(self.refresh)
        self.refresh()
        self.setMinimumWidth(480)

    def refresh(self):
        lang = self.options.language.currentData()
        self.setWindowTitle("Flint · " + tr("Язык и тема", lang))
        self.start.setText(tr("Продолжить", lang))
        self.setStyleSheet(ap.style(STYLE, self.options.theme.currentData()))



class WelcomeDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Знакомство с Flint")
        self.setWindowIcon(tanuki_icon())
        self.welcome_css = STYLE + """
            QLabel { font-size: 14px; }
            #Intro { font-size: 25px; font-weight: bold; color: #ffd59a; }
            #Tech { color: #cbb89f; font-size: 13px; }
            #RiskBox { background: #33251e; border: 1px solid #815136; border-radius: 14px; }
            #RiskTitle { color: #ffbd75; font-size: 17px; font-weight: bold; }
            #Terms { color: #ffdfbd; font-weight: bold; }
            QCheckBox { font-size: 14px; spacing: 9px; }
            QPushButton:disabled { color: #ad9a87; background: #40342c; }
            QPushButton#Start:enabled { background: #f2a650; color: #24180e; font-weight: bold; }
            QPushButton#Start:hover:enabled { background: #ffbd75; }
        """
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 18, 22, 18)
        outer.setSpacing(10)
        self.options = AppearanceControls()
        outer.addWidget(self.options)
        self.translated = []

        def paragraph(layout, text, name=""):
            label = QLabel(text, objectName=name)
            label.setWordWrap(True)
            layout.addWidget(label)
            self.translated.append((label, text))

        header = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(tanuki_icon().pixmap(102, 124))
        header.addWidget(icon)
        intro = QVBoxLayout()
        paragraph(intro, "Привет, я Flint!", "Intro")
        paragraph(intro, "Я виртуальный тануки и ИИ-помощник на рабочем столе. "
                         "Со мной можно общаться, придумывать истории и решать задачи на компьютере.")
        header.addLayout(intro, 1)
        outer.addLayout(header)
        paragraph(outer, "Flint создан на Python с помощью PySide6 (Qt). Ответы генерирует выбранная "
                         "вами модель через OpenAI-совместимый API. Если модель облачная, сообщения, "
                         "вложения и результаты команд могут передаваться её провайдеру.", "Tech")

        card = QFrame(objectName="RiskBox")
        notice = QVBoxLayout(card)
        notice.setContentsMargins(16, 14, 16, 14)
        notice.setSpacing(9)
        paragraph(notice, "Доступ к компьютеру и ответственность", "RiskTitle")
        paragraph(notice, "Flint может читать и изменять файлы, запускать программы и выполнять команды. "
                          "ИИ может ошибаться. Проверяйте команды перед подтверждением и сохраняйте "
                          "резервные копии важных файлов.")
        paragraph(notice, "Вы используете Flint на свой риск. В пределах, допускаемых законом, "
                          "автор программы не несёт ответственности за любые изменения на вашем "
                          "компьютере, потерю данных или иной ущерб, связанные с использованием Flint.", "Terms")
        outer.addWidget(card)
        self.ack = QCheckBox("Я ознакомился с предупреждением и принимаю риски")
        outer.addWidget(self.ack)
        actions = QHBoxLayout()
        actions.addStretch()
        leave = QPushButton("Выйти")
        leave.setAutoDefault(False)
        leave.clicked.connect(self.reject)
        actions.addWidget(leave)
        self.start = QPushButton("Запустить Flint", objectName="Start")
        self.start.setEnabled(False)
        self.start.setAutoDefault(False)
        self.ack.toggled.connect(self.start.setEnabled)
        self.start.clicked.connect(self.accept)
        actions.addWidget(self.start)
        outer.addLayout(actions)
        self.translated.extend((widget, widget.text()) for widget in (self.ack, leave, self.start))
        self.setFixedWidth(570)
        self.options.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        lang = self.options.language.currentData()
        self.setWindowTitle(tr("Знакомство с Flint", lang))
        for widget, original in self.translated:
            widget.setText(tr(original, lang))
        self.setStyleSheet(ap.style(self.welcome_css, self.options.theme.currentData()))
        self.layout().activate()
        self.adjustSize()


class Wardrobe(QDialog):
    def __init__(self, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Костюмы Flint"))
        self.setStyleSheet(ap.style(STYLE + """
            QToolButton { background: #302721; color: #f3e6cc; border: 2px solid transparent;
                          border-radius: 14px; font-size: 13px; }
            QToolButton:hover { background: #46372e; }
            QToolButton:checked { border-color: #f4a554; background: #503623; }
            #Stage { background: #2b2420; border-radius: 16px; }
            #Title { color: #ffd59a; font-size: 18px; font-weight: bold; }
        """))
        row = QHBoxLayout(self)
        stage = QFrame(objectName="Stage")
        stage.setFixedWidth(238)
        left = QVBoxLayout(stage)
        self.preview = OutfitPreview(current)
        self.title = QLabel(objectName="Title", alignment=Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.pose = QComboBox()
        for state, label in zip(STATES, (tr("На месте"), tr("Ходьба"), tr("Сидит"), tr("Спит"), tr("Думает"), tr("Говорит"), tr("Радуется"))):
            self.pose.addItem(label, state)
        self.pose.currentIndexChanged.connect(self.set_pose)
        left.addWidget(self.title)
        left.addWidget(self.preview, 1)
        left.addWidget(self.pose)
        self.apply = QPushButton(tr("Надеть"), objectName="Send")
        self.apply.clicked.connect(self.accept)
        left.addWidget(self.apply)
        cancel = QPushButton(tr("Закрыть"))
        cancel.clicked.connect(self.reject)
        left.addWidget(cancel)
        row.addWidget(stage)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        grid_widget = QWidget(objectName="OutfitGrid")
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(4, 0, 8, 0)
        grid.setSpacing(8)
        self.group = QButtonGroup(self)
        self.current = current
        for i, (key, (name, *_)) in enumerate(OUTFITS.items()):
            button = QToolButton()
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setIcon(tanuki_icon(key))
            button.setIconSize(QSize(88, 107))
            button.setText(tr(name))
            button.setFixedSize(158, 146)
            button.setCheckable(True)
            button.setChecked(key == current)
            self.group.addButton(button)
            button.clicked.connect(lambda checked, k=key: self.select(k))
            grid.addWidget(button, i // 3, i % 3)
        scroll.setWidget(grid_widget)
        row.addWidget(scroll)
        self.resize(800, 484)
        self.select(current)
        QTimer.singleShot(0, lambda: scroll.ensureWidgetVisible(self.group.checkedButton()))

    def set_pose(self):
        self.preview.pose = self.pose.currentData()

    def select(self, key):
        self.preview.key = key
        self.title.setText(tr(OUTFITS[key][0]))
        self.apply.setEnabled(key != self.current)
        self.apply.setText(tr("Уже надето") if key == self.current else tr("Надеть"))



class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(tr("Настройки Flint"))
        self.resize(660, 600)
        self.setStyleSheet(ap.style(STYLE))
        lay = QVBoxLayout(self)
        self.options = AppearanceControls()
        self.options.changed.connect(self.preview_theme)
        lay.addWidget(self.options)
        tabs = QTabWidget()
        lay.addWidget(tabs)

        def spin(lo, hi, step, val, dec=True):
            w = QDoubleSpinBox() if dec else QSpinBox()
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setValue(val)
            return w

        # --- Модель ---
        t = QWidget(); f = QFormLayout(t)
        self.preset = QComboBox()
        self.preset.addItems([tr("— выбрать пресет —")] + [tr(key) for key in config.PRESETS])
        self.preset.currentTextChanged.connect(self._apply_preset)
        self.api_base = QLineEdit(cfg["api_base"])
        self.api_key = QLineEdit(cfg["api_key"], echoMode=QLineEdit.Password)
        self.model = QLineEdit(cfg["model"])
        f.addRow(tr("Пресет:"), self.preset)
        f.addRow("API URL:", self.api_base)
        f.addRow(tr("API ключ:"), self.api_key)
        f.addRow(tr("Модель:"), self.model)
        f.addRow(QLabel(tr("Одна модель для обоих чатов. Для ассистента нужен tool calling,\n"
                        "для фото — vision. Локально ключ не нужен.")))
        tabs.addTab(t, tr("🧠 Модель"))

        # --- Ассистент ---
        t = QWidget(); v = QVBoxLayout(t)
        f2 = QFormLayout()
        self.temp = spin(0, 2, 0.1, float(cfg["temperature"]))
        self.max_hist = spin(4, 400, 2, int(cfg["max_history"]), dec=False)
        self.confirm = QCheckBox(tr("Спрашивать подтверждение перед командами и записью файлов"),
                                 checked=bool(cfg["confirm_actions"]))
        f2.addRow(tr("Температура:"), self.temp)
        f2.addRow(tr("Память (сообщений):"), self.max_hist)
        f2.addRow(self.confirm)
        v.addLayout(f2)
        v.addWidget(QLabel(tr("Системный промпт ассистента:")))
        self.sys_prompt = QPlainTextEdit(cfg["system_prompt"])
        v.addWidget(self.sys_prompt, 1)
        b = QPushButton(tr("Сбросить по умолчанию"))
        b.clicked.connect(lambda: self.sys_prompt.setPlainText(config.DEFAULT_SYSTEM_PROMPT))
        v.addWidget(b)
        tabs.addTab(t, tr("💼 Ассистент"))

        # --- РП-чат ---
        t = QWidget(); v = QVBoxLayout(t)
        f3 = QFormLayout()
        self.rp_temp = spin(0, 2, 0.1, float(cfg["rp_temperature"]))
        self.rp_hist = spin(4, 400, 2, int(cfg["rp_max_history"]), dec=False)
        self.rp_tools = QCheckBox(tr("Разрешить доступ к ПК в РП-чате"), checked=bool(cfg["roleplay_tools"]))
        self.user_name = QLineEdit(cfg["user_name"], placeholderText=tr("как Flint будет тебя называть"))
        self.user_persona = QLineEdit(cfg["user_persona"], placeholderText=tr("кто ты в истории (свой персонаж)"))
        f3.addRow(tr("Температура:"), self.rp_temp)
        f3.addRow(tr("Память (сообщений):"), self.rp_hist)
        f3.addRow(tr("Твоё имя:"), self.user_name)
        f3.addRow(tr("Твоя персона:"), self.user_persona)
        f3.addRow(self.rp_tools)
        v.addLayout(f3)
        v.addWidget(QLabel(tr("Карточка персонажа / правила РП:")))
        self.rp_prompt = QPlainTextEdit(cfg["roleplay_prompt"])
        v.addWidget(self.rp_prompt, 2)
        v.addWidget(QLabel(tr("Первое сообщение (приветствие в новом чате):")))
        self.rp_greeting = QPlainTextEdit(cfg["rp_greeting"])
        self.rp_greeting.setFixedHeight(70)
        v.addWidget(self.rp_greeting)
        b = QPushButton(tr("Сбросить карточку и приветствие по умолчанию"))
        b.clicked.connect(lambda: (self.rp_prompt.setPlainText(config.DEFAULT_ROLEPLAY_PROMPT),
                                   self.rp_greeting.setPlainText(config.DEFAULT_RP_GREETING)))
        v.addWidget(b)
        self.advanced = QPushButton(tr("+  Расширенные настройки"))
        self.advanced.setCheckable(True)
        self.advanced.setAutoDefault(False)
        v.addWidget(self.advanced)
        self.panel = QWidget()
        form = QFormLayout(self.panel)
        form.setContentsMargins(0, 5, 0, 5)
        self.tokens = spin(0, 131072, 64, cfg.get("rp_max_tokens", 0), False)
        self.tokens.setSpecialValueText(tr("По умолчанию"))
        self.penalty = spin(0, 2, .05, cfg.get("rp_frequency_penalty", 0))
        self.penalty.setToolTip(tr("Чем выше значение, тем реже повторяются уже использованные слова."))
        self.top_p = spin(.01, 1, .05, cfg.get("rp_top_p", 1))
        self.top_p.setToolTip(tr("Меньше — более предсказуемый выбор слов. 1 — без дополнительного ограничения."))
        form.addRow(tr("Лимит ответа (Max Tokens)"), self.tokens)
        form.addRow(tr("Штраф за повторы (Frequency Penalty)"), self.penalty)
        form.addRow(tr("Разнообразие (Top-P)"), self.top_p)
        self.compress = QCheckBox(tr("Сжимать старые сообщения"), checked=cfg.get("rp_summary", False))
        form.addRow(self.compress)
        note = QLabel(tr("Когда история выйдет за лимит памяти, Flint отправит старые реплики выбранной модели "
                      "для сводки. Это дополнительные запросы. Сводка и история сохраняются на компьютере до очистки чата."))
        note.setWordWrap(True)
        form.addRow(note)
        form.addRow(QLabel(tr("Мини-лорбук  •  одна запись на строку")))
        self.lore = QPlainTextEdit(cfg.get("rp_lore", ""))
        self.lore.setFixedHeight(102)
        self.lore.setPlaceholderText(tr("Маяк, маяке = На маяке живёт смотритель Ян.\nЛира = Лира боится грозы."))
        form.addRow(self.lore)
        tip = QLabel(tr("Ключи через запятую = факт. Совпадения ищутся по целым словам в последних 6 репликах без учёта регистра."))
        tip.setWordWrap(True)
        form.addRow(tip)
        v.addWidget(self.panel)
        self.panel.hide()
        self.rp_scroll = QScrollArea()
        self.rp_scroll.setWidgetResizable(True)
        self.rp_scroll.setFrameShape(QFrame.NoFrame)
        t.setObjectName("RPPage")
        self.rp_scroll.setWidget(t)
        self.rp_prompt.setMinimumHeight(100)
        self.advanced.toggled.connect(self.toggle_advanced)
        tabs.addTab(self.rp_scroll, tr("🎭 РП-чат"))


        # --- Живой Flint ---
        t = QWidget(); f = QFormLayout(t)
        self.ping_on = QCheckBox(tr("Flint иногда пишет первым"), checked=bool(cfg["ping_enabled"]))
        self.ping_min = spin(0.1, 48, 0.5, float(cfg["ping_min_hours"]))
        self.ping_max = spin(0.1, 48, 0.5, float(cfg["ping_max_hours"]))
        self.ping_chat = QComboBox()
        self.ping_chat.addItem(tr("Ассистент"), "assistant")
        self.ping_chat.addItem(tr("РП-чат"), "rp")
        self.ping_chat.setCurrentIndex(1 if cfg["ping_chat"] == "rp" else 0)
        self.presence_on = QCheckBox(tr("Уходить в офлайн («был 5 минут назад»)"), checked=bool(cfg["presence_enabled"]))
        self.online_min = spin(0.5, 120, 0.5, float(cfg["online_minutes"]))
        f.addRow(self.ping_on)
        f.addRow(tr("Писать не чаще, чем раз в (часов):"), self.ping_min)
        f.addRow(tr("И не реже, чем раз в (часов):"), self.ping_max)
        f.addRow(tr("В какой чат:"), self.ping_chat)
        f.addRow(QLabel(" "))
        f.addRow(self.presence_on)
        f.addRow(tr("Уходить в офлайн примерно через (минут):"), self.online_min)
        tabs.addTab(t, tr("💬 Живой Flint"))

        # --- Питомец ---
        t = QWidget(); f = QFormLayout(t)
        self.scale = spin(0.5, 3, 0.1, float(cfg["pet_scale"]))
        self.speed = spin(0.5, 10, 0.5, float(cfg["pet_speed"]))
        self.walk = QCheckBox(tr("Гулять по экрану"), checked=bool(cfg["pet_walk"]))
        self.chatter = QCheckBox(tr("Иногда болтать самому (облачка над головой)"), checked=bool(cfg["pet_chatter"]))
        f.addRow(tr("Размер:"), self.scale)
        f.addRow(tr("Скорость:"), self.speed)
        f.addRow(self.walk)
        f.addRow(self.chatter)
        tabs.addTab(t, tr("🐾 Питомец"))

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText(tr("Сохранить"))
        bb.button(QDialogButtonBox.Cancel).setText(tr("Отмена"))
        self.buttons = bb
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def preview_theme(self):
        lang = self.options.language.currentData()
        self.buttons.button(QDialogButtonBox.Save).setText(tr("Сохранить", lang))
        self.buttons.button(QDialogButtonBox.Cancel).setText(tr("Отмена", lang))
        self.setStyleSheet(ap.style(STYLE, self.options.theme.currentData()))

    def toggle_advanced(self, opened):
        self.panel.setVisible(opened)
        self.advanced.setText(("−" if opened else "+") + tr("  Расширенные настройки"))
        if opened:
            QTimer.singleShot(0, lambda: self.rp_scroll.verticalScrollBar().setValue(
                self.rp_scroll.verticalScrollBar().maximum()))

    def _apply_preset(self, name):
        name = next((key for key in config.PRESETS if tr(key) == name), name)
        if name in config.PRESETS:
            url, model = config.PRESETS[name]
            self.api_base.setText(url)
            self.model.setText(model)

    def _save(self):
        for number, line in enumerate(self.lore.toPlainText().splitlines(), 1):
            keys, _, fact = line.partition("=")
            if line.strip() and (not fact.strip() or not any(k.strip() for k in keys.split(","))):
                self.advanced.setChecked(True)
                self.lore.setFocus()
                QMessageBox.warning(self, tr("Мини-лорбук"), (f"Line {number}. Separate keywords and the fact with =" if ap.language == "en" else f"Строка {number}. Укажи ключи и факт через знак ="))
                return
        lo, hi = self.ping_min.value(), self.ping_max.value()
        self.cfg.update({
            **self.options.values(),
            "api_base": self.api_base.text().strip(), "api_key": self.api_key.text().strip(),
            "model": self.model.text().strip(),
            "temperature": self.temp.value(), "max_history": self.max_hist.value(),
            "confirm_actions": self.confirm.isChecked(), "system_prompt": self.sys_prompt.toPlainText(),
            "rp_max_tokens": self.tokens.value(), "rp_frequency_penalty": self.penalty.value(),
            "rp_top_p": self.top_p.value(), "rp_summary": self.compress.isChecked(),
            "rp_lore": self.lore.toPlainText().strip(),
            "rp_temperature": self.rp_temp.value(), "rp_max_history": self.rp_hist.value(),
            "roleplay_tools": self.rp_tools.isChecked(), "roleplay_prompt": self.rp_prompt.toPlainText(),
            "rp_greeting": self.rp_greeting.toPlainText().strip(),
            "user_name": self.user_name.text().strip(), "user_persona": self.user_persona.text().strip(),
            "ping_enabled": self.ping_on.isChecked(), "ping_min_hours": min(lo, hi), "ping_max_hours": max(lo, hi),
            "ping_chat": self.ping_chat.currentData(),
            "presence_enabled": self.presence_on.isChecked(), "online_minutes": self.online_min.value(),
            "pet_scale": self.scale.value(), "pet_speed": self.speed.value(),
            "pet_walk": self.walk.isChecked(), "pet_chatter": self.chatter.isChecked(),
        })
        config.save(self.cfg)
        self.accept()