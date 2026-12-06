"""Интерфейс в стиле Telegram: список чатов слева, переписка справа."""
import datetime
import html
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QTimer, QUrl, QRectF
from PySide6.QtGui import QImage, QPixmap, QPainter, QPainterPath, QColor, QFontMetrics
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QPlainTextEdit, QDialog, QTabWidget, QFormLayout, QLineEdit, QComboBox,
                               QDoubleSpinBox, QSpinBox, QCheckBox, QDialogButtonBox, QFrame, QFileDialog,
                               QStackedWidget)

import config
from brain import is_image
from pet import draw_tanuki, SPRITES_DIR, OUTFITS

ATT_DIR = config.APP_DIR / "attachments"
ATT_DIR.mkdir(exist_ok=True)

MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

STYLE = """
* { font-family: 'Segoe UI', 'Inter', 'Noto Sans', sans-serif; }
#Root, QDialog { background: #1a1512; }
QLabel { color: #f3e6cc; }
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
        return "Сегодня"
    if d == today - datetime.timedelta(days=1):
        return "Вчера"
    s = f"{d.day} {MONTHS[d.month - 1]}"
    return s if d.year == today.year else f"{s} {d.year}"


def fmt_short(ts) -> str:
    if not ts:
        return ""
    d = datetime.date.fromtimestamp(ts)
    days = (datetime.date.today() - d).days
    if days == 0:
        return fmt_time(ts)
    if 0 < days < 7:
        return WEEKDAYS[d.weekday()]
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


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code style='background:#15110f;color:#ffd59a;'>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])", r"<i style='color:#c9a77c'>\1</i>", s)
    s = re.sub(r"(https?://[^\s<]+)", r"<a style='color:#f0a95b' href='\1'>\1</a>", s)
    return s


def _is_table_sep(line: str) -> bool:
    s = line.strip()
    return bool(s) and "-" in s and "|" in s and set(s) <= set("|:- \t")


def _table_cells(line: str) -> list:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _table_html(header, seps, rows) -> str:
    aligns = []
    for c in seps:
        c = c.strip()
        aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left")
    n = len(header)
    out = ("<table border='1' cellspacing='0' cellpadding='6' "
           "style='border-collapse:collapse; border-color:#5a4a3d; margin-top:4px; margin-bottom:4px;'>")
    for r, cells in enumerate([header] + rows):
        tag = "th" if r == 0 else "td"
        bg = " bgcolor='#3a2f28'" if r == 0 else (" bgcolor='#2a221d'" if r % 2 == 0 else "")
        out += "<tr>"
        for i in range(n):
            cell = cells[i] if i < len(cells) else ""
            al = aligns[i] if i < len(aligns) else "left"
            out += f"<{tag} align='{al}'{bg}>{_inline(cell)}</{tag}>"
        out += "</tr>"
    return out + "</table>"


def _text_html(part: str) -> str:
    lines = part.split("\n")
    chunks = []                      # (это блок?, html)
    i = 0
    while i < len(lines):
        line = lines[i]
        if "|" in line and i + 1 < len(lines) and _is_table_sep(lines[i + 1]):
            header, seps = _table_cells(line), _table_cells(lines[i + 1])
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_table_cells(lines[i]))
                i += 1
            chunks.append((True, _table_html(header, seps, rows)))
            continue
        stripped = line.strip()
        h = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        b = re.match(r"^(\s*)[-*•]\s+(.*)$", line)
        if stripped in ("---", "***", "___"):
            chunks.append((True, "<hr>"))
        elif h:
            size = {1: 17, 2: 16, 3: 15}.get(len(h.group(1)), 14)
            chunks.append((False, f"<span style='font-size:{size}px'><b>{_inline(h.group(2))}</b></span>"))
        elif b:
            pad = "&nbsp;" * (2 + len(b.group(1).replace("\t", "    ")))
            chunks.append((False, pad + "• " + _inline(b.group(2))))
        else:
            chunks.append((False, _inline(line)))
        i += 1
    out, prev_text = "", False
    for is_block, h in chunks:
        if is_block:
            out += h
            prev_text = False
        else:
            if prev_text:
                out += "<br>"
            out += h
            prev_text = True
    return out


def md_to_html(text: str) -> str:
    parts = text.split("```")
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            first, _, rest = part.partition("\n")
            body = rest if re.fullmatch(r"[\w+#.-]*", first.strip()) else part
            out.append("<pre style='background:#15110f;color:#e8d9bf;padding:8px;"
                       f"font-family:Consolas,monospace;font-size:12px;'>{html.escape(body.strip())}</pre>")
        else:
            out.append(_text_html(part))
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
        self.btn_prev = QPushButton("◀", objectName="Swipe", toolTip="Предыдущий вариант")
        self.counter = QLabel("", objectName="Time")
        self.btn_next = QPushButton("▶", objectName="Swipe", toolTip="Следующий вариант")
        self.btn_regen = QPushButton("🔄", objectName="Swipe", toolTip="Перегенерировать ответ")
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
            text = "печатает…"
        else:
            text = ("Вы: " if from_user else "") + (preview or "")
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
        self.status = QLabel("в сети")
        col.addWidget(self.status)
        hl.addWidget(av)
        hl.addSpacing(8)
        hl.addLayout(col)
        hl.addStretch()
        clear_btn = QPushButton("🧹", toolTip="Очистить этот чат")
        clear_btn.clicked.connect(lambda: self.clear.emit())
        set_btn = QPushButton("⚙", toolTip="Настройки")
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
        attach_btn = QPushButton("📎", toolTip="Прикрепить файл или фото")
        attach_btn.setFixedSize(42, 56)
        attach_btn.clicked.connect(self._pick_files)
        hint = "Напишите сообщение…" if not self.rp else "Ваше действие или реплика…  (*действие* в звёздочках)"
        self.input = InputBox(placeholderText=hint)
        self.input.setFixedHeight(56)
        self.input.submit.connect(self._send)
        self.input.image_pasted.connect(self._paste_image)
        self.input.files_dropped.connect(self.add_files)
        self.send_btn = QPushButton("➤", objectName="Send", toolTip="Отправить")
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
        self.status.setStyleSheet("color:#e0913f;font-size:11px;" if active else "color:#a89580;font-size:11px;")

    def set_busy(self, busy: bool):
        self.busy = busy
        if busy:
            self.send_btn.setText("■")
            self.send_btn.setObjectName("Stop")
            self.send_btn.setToolTip("Остановить ответ")
        else:
            self.send_btn.setText("➤")
            self.send_btn.setObjectName("Send")
            self.send_btn.setToolTip("Отправить")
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
        files, _ = QFileDialog.getOpenFileNames(self, "Прикрепить файлы", str(Path.home()))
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
                self._insert(self._service(fmt_day(ts)))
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
        self.setStyleSheet(STYLE)

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        side = QFrame(objectName="Sidebar")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(280)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(10, 10, 10, 10)
        sv.setSpacing(4)
        self.search = QLineEdit(placeholderText="Поиск", objectName="Search")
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


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Настройки Flint")
        self.resize(660, 600)
        self.setStyleSheet(STYLE)
        lay = QVBoxLayout(self)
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
        self.preset.addItems(["— выбрать пресет —"] + list(config.PRESETS))
        self.preset.currentTextChanged.connect(self._apply_preset)
        self.api_base = QLineEdit(cfg["api_base"])
        self.api_key = QLineEdit(cfg["api_key"], echoMode=QLineEdit.Password)
        self.model = QLineEdit(cfg["model"])
        f.addRow("Пресет:", self.preset)
        f.addRow("API URL:", self.api_base)
        f.addRow("API ключ:", self.api_key)
        f.addRow("Модель:", self.model)
        f.addRow(QLabel("Одна модель для обоих чатов. Для ассистента нужен tool calling,\n"
                        "для фото — vision. Локально ключ не нужен."))
        tabs.addTab(t, "🧠 Модель")

        # --- Ассистент ---
        t = QWidget(); v = QVBoxLayout(t)
        f2 = QFormLayout()
        self.temp = spin(0, 2, 0.1, float(cfg["temperature"]))
        self.max_hist = spin(4, 400, 2, int(cfg["max_history"]), dec=False)
        self.confirm = QCheckBox("Спрашивать подтверждение перед командами и записью файлов",
                                 checked=bool(cfg["confirm_actions"]))
        f2.addRow("Температура:", self.temp)
        f2.addRow("Память (сообщений):", self.max_hist)
        f2.addRow(self.confirm)
        v.addLayout(f2)
        v.addWidget(QLabel("Системный промпт ассистента:"))
        self.sys_prompt = QPlainTextEdit(cfg["system_prompt"])
        v.addWidget(self.sys_prompt, 1)
        b = QPushButton("Сбросить по умолчанию")
        b.clicked.connect(lambda: self.sys_prompt.setPlainText(config.DEFAULT_SYSTEM_PROMPT))
        v.addWidget(b)
        tabs.addTab(t, "💼 Ассистент")

        # --- РП-чат ---
        t = QWidget(); v = QVBoxLayout(t)
        f3 = QFormLayout()
        self.rp_temp = spin(0, 2, 0.1, float(cfg["rp_temperature"]))
        self.rp_hist = spin(4, 400, 2, int(cfg["rp_max_history"]), dec=False)
        self.rp_tools = QCheckBox("Разрешить доступ к ПК в РП-чате", checked=bool(cfg["roleplay_tools"]))
        self.user_name = QLineEdit(cfg["user_name"], placeholderText="как Flint будет тебя называть")
        self.user_persona = QLineEdit(cfg["user_persona"], placeholderText="кто ты в истории (свой персонаж)")
        f3.addRow("Температура:", self.rp_temp)
        f3.addRow("Память (сообщений):", self.rp_hist)
        f3.addRow("Твоё имя:", self.user_name)
        f3.addRow("Твоя персона:", self.user_persona)
        f3.addRow(self.rp_tools)
        v.addLayout(f3)
        v.addWidget(QLabel("Карточка персонажа / правила РП:"))
        self.rp_prompt = QPlainTextEdit(cfg["roleplay_prompt"])
        v.addWidget(self.rp_prompt, 2)
        v.addWidget(QLabel("Первое сообщение (приветствие в новом чате):"))
        self.rp_greeting = QPlainTextEdit(cfg["rp_greeting"])
        self.rp_greeting.setFixedHeight(70)
        v.addWidget(self.rp_greeting)
        b = QPushButton("Сбросить карточку и приветствие по умолчанию")
        b.clicked.connect(lambda: (self.rp_prompt.setPlainText(config.DEFAULT_ROLEPLAY_PROMPT),
                                   self.rp_greeting.setPlainText(config.DEFAULT_RP_GREETING)))
        v.addWidget(b)
        tabs.addTab(t, "🎭 РП-чат")

        # --- Живой Flint ---
        t = QWidget(); f = QFormLayout(t)
        self.ping_on = QCheckBox("Flint иногда пишет первым", checked=bool(cfg["ping_enabled"]))
        self.ping_min = spin(0.1, 48, 0.5, float(cfg["ping_min_hours"]))
        self.ping_max = spin(0.1, 48, 0.5, float(cfg["ping_max_hours"]))
        self.ping_chat = QComboBox()
        self.ping_chat.addItem("Ассистент", "assistant")
        self.ping_chat.addItem("РП-чат", "rp")
        self.ping_chat.setCurrentIndex(1 if cfg["ping_chat"] == "rp" else 0)
        self.presence_on = QCheckBox("Уходить в офлайн («был 5 минут назад»)", checked=bool(cfg["presence_enabled"]))
        self.online_min = spin(0.5, 120, 0.5, float(cfg["online_minutes"]))
        f.addRow(self.ping_on)
        f.addRow("Писать не чаще, чем раз в (часов):", self.ping_min)
        f.addRow("И не реже, чем раз в (часов):", self.ping_max)
        f.addRow("В какой чат:", self.ping_chat)
        f.addRow(QLabel(" "))
        f.addRow(self.presence_on)
        f.addRow("Уходить в офлайн примерно через (минут):", self.online_min)
        tabs.addTab(t, "💬 Живой Flint")

        # --- Питомец ---
        t = QWidget(); f = QFormLayout(t)
        self.scale = spin(0.5, 3, 0.1, float(cfg["pet_scale"]))
        self.speed = spin(0.5, 10, 0.5, float(cfg["pet_speed"]))
        self.walk = QCheckBox("Гулять по экрану", checked=bool(cfg["pet_walk"]))
        self.chatter = QCheckBox("Иногда болтать самому (облачка над головой)", checked=bool(cfg["pet_chatter"]))
        f.addRow("Размер:", self.scale)
        f.addRow("Скорость:", self.speed)
        self.outfit = QComboBox()
        for key, (name, _desc) in OUTFITS.items():
            self.outfit.addItem(name, key)
        idx = self.outfit.findData(cfg.get("outfit", "classic"))
        self.outfit.setCurrentIndex(max(0, idx))
        f.addRow("Одежда:", self.outfit)
        f.addRow(self.walk)
        f.addRow(self.chatter)
        tabs.addTab(t, "🐾 Питомец")

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _apply_preset(self, name):
        if name in config.PRESETS:
            url, model = config.PRESETS[name]
            self.api_base.setText(url)
            self.model.setText(model)

    def _save(self):
        lo, hi = self.ping_min.value(), self.ping_max.value()
        self.cfg.update({
            "api_base": self.api_base.text().strip(), "api_key": self.api_key.text().strip(),
            "model": self.model.text().strip(),
            "temperature": self.temp.value(), "max_history": self.max_hist.value(),
            "confirm_actions": self.confirm.isChecked(), "system_prompt": self.sys_prompt.toPlainText(),
            "rp_temperature": self.rp_temp.value(), "rp_max_history": self.rp_hist.value(),
            "roleplay_tools": self.rp_tools.isChecked(), "roleplay_prompt": self.rp_prompt.toPlainText(),
            "rp_greeting": self.rp_greeting.toPlainText().strip(),
            "user_name": self.user_name.text().strip(), "user_persona": self.user_persona.text().strip(),
            "ping_enabled": self.ping_on.isChecked(), "ping_min_hours": min(lo, hi), "ping_max_hours": max(lo, hi),
            "ping_chat": self.ping_chat.currentData(),
            "presence_enabled": self.presence_on.isChecked(), "online_minutes": self.online_min.value(),
            "pet_scale": self.scale.value(), "pet_speed": self.speed.value(),
            "pet_walk": self.walk.isChecked(), "pet_chatter": self.chatter.isChecked(),
            "outfit": self.outfit.currentData(),
        })
        config.save(self.cfg)
        self.accept()