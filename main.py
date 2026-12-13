"""Flint — ИИ-тануки на рабочем столе. Запуск: python main.py"""
import datetime
from pathlib import Path
import random
import re
import sys
import threading
import time

from PySide6.QtCore import QStandardPaths, QObject, QThread, Signal, Slot, QTimer, QEvent
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

import appearance as ap
from appearance import tr
import config
import brain
from updater import UpdateCheck
from pet import OUTFITS, PetWidget, tanuki_icon
from ui import ChatWindow, SettingsDialog, Wardrobe, WelcomeDialog, AppearanceDialog

WAKE_LINES = ["*потягивается* О, привет!", "*трёт глаза лапкой* Я тут!",
              "*зевает* Мм, что-то случилось?", "Онлайн! *виляет хвостом*"]
SLEEP_LINES = ["*сворачивается клубочком*", "Пойду вздремну… 💤", "*уткнулся носом в хвост*"]
PEEK_LINES = ["*сонно оглядывается*", "*заглянул на минутку*", "Так, что тут у нас…"]


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def last_seen_text(ts: float) -> str:
    sec = int(time.time() - ts)
    if ap.language == "en" and sec >= 60:
        if sec < 3600:
            return f"last seen {sec // 60} min ago"
        if sec < 43200:
            return f"last seen {sec // 3600} h ago"
        seen = datetime.datetime.fromtimestamp(ts)
        delta = (datetime.date.today() - seen.date()).days
        if delta in (0, 1):
            day = "today" if delta == 0 else "yesterday"
            return f"last seen {day} at {seen:%H:%M}"
        return f"last seen {seen:%d.%m.%Y}"
    if sec < 60:
        return tr("был только что")
    mins = sec // 60
    if mins < 60:
        return f"был {mins} {plural(mins, 'минуту', 'минуты', 'минут')} назад"
    hours = mins // 60
    if hours < 12:
        return f"был {hours} {plural(hours, 'час', 'часа', 'часов')} назад"
    seen = datetime.datetime.fromtimestamp(ts)
    today = datetime.date.today()
    if seen.date() == today:
        return f"был сегодня в {seen:%H:%M}"
    if seen.date() == today - datetime.timedelta(days=1):
        return f"был вчера в {seen:%H:%M}"
    if (today - seen.date()).days < 7:
        return tr("был недавно")
    return f"был {seen:%d.%m.%Y}"


def short_text(text: str, n: int = 140) -> str:
    s = re.sub(r"```.*?```", tr("[код]"), text or "", flags=re.S).strip()
    return s[:n] + ("…" if len(s) > n else "")


class Presence(QObject):
    """Статус: в сети / был N минут назад / печатает…"""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.online = True
        self.last_seen = time.time()
        self.dots = 0
        self.offline_at = time.time() + self._span()
        self.next_peek = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(500)

    def _span(self) -> float:
        m = float(self.app.cfg.get("online_minutes", 3))
        return random.uniform(m * 0.7, m * 1.5) * 60

    def touch(self):
        if not self.online:
            self.go_online(tr(random.choice(WAKE_LINES)))
        self.offline_at = time.time() + self._span()
        self.render()

    def go_online(self, line=None):
        self.online = True
        self.next_peek = None
        pet = self.app.pet
        if pet.busy == "sleep":
            pet.set_busy(None)
        pet.set_state("idle")
        if line:
            pet.say(line, 2500)
        self.render()

    def go_offline(self):
        self.online = False
        self.last_seen = time.time()
        self.app.pet.set_busy("sleep")
        self.app.pet.say(tr(random.choice(SLEEP_LINES)), 3000)
        self.next_peek = time.time() + random.uniform(8, 30) * 60
        self.render()

    def toggle(self):
        if self.online:
            self.go_offline()
        else:
            self.touch()

    def _tick(self):
        now = time.time()
        if self.app.cfg.get("presence_enabled", True):
            if self.online and not self.app.workers and now >= self.offline_at:
                self.go_offline()
            elif not self.online and self.next_peek and now >= self.next_peek:
                self.go_online(tr(random.choice(PEEK_LINES)))
                self.offline_at = now + random.uniform(40, 150)
        elif not self.online:
            self.go_online()
        self.dots = (self.dots + 1) % 4
        self.render()

    def render(self):
        base = tr("в сети") if self.online else last_seen_text(self.last_seen)
        for view in self.app.window.views.values():
            if view.busy:
                act = view.activity or ""
                txt = (tr("работает: ") + act[5:][:40]) if act.startswith("tool:") else tr("печатает") + "." * self.dots
                view.set_status(txt, True)
            else:
                view.set_status(base, self.online)
        self.app.tray.setToolTip(f"Flint — {base}")


class Pinger(QObject):
    """Раз в несколько часов Flint сам пишет в чат."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        now = time.time()
        nxt = config.load_state().get("next_ping")
        if not isinstance(nxt, (int, float)):
            nxt = now + self._span()
        elif nxt < now:                         # пока программа была выключена — напишет вскоре после запуска
            nxt = now + random.uniform(3, 15) * 60
        self.next = nxt
        self._save()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(20_000)

    def _span(self) -> float:
        c = self.app.cfg
        lo = float(c.get("ping_min_hours", 3))
        hi = max(lo, float(c.get("ping_max_hours", 5)))
        return random.uniform(lo, hi) * 3600

    def _save(self):
        st = config.load_state()
        st["next_ping"] = self.next
        config.save_state(st)

    def reschedule(self):
        self.next = time.time() + self._span()
        self._save()

    def _tick(self):
        if not self.app.cfg.get("ping_enabled", True) or time.time() < self.next:
            return
        cid = self.app.cfg.get("ping_chat", "assistant")
        if cid not in self.app.sessions:
            cid = "assistant"
        if cid in self.app.workers or QApplication.activeModalWidget():
            return
        self.reschedule()
        self.app.ping(cid)


class Worker(QThread):
    delta = Signal(str, str)
    done = Signal(str, object)
    failed = Signal(str, str)
    tool = Signal(str, str)
    need_confirm = Signal(str, str)

    def __init__(self, session, mode: str):
        super().__init__()
        self.session = session
        self.cid = session.cid
        self.mode = mode
        self.cancel = brain.CancelToken()
        self.event = threading.Event()
        self.allowed = False

    def _ask(self, message):
        self.event.clear()
        self.need_confirm.emit(self.cid, message)
        self.event.wait()
        return self.allowed

    def _ask_continue(self, completed, batch_size):
        if ap.language == "en":
            return self._ask(f"Flint has completed {completed} tool rounds. Allow up to {batch_size} more?")
        return self._ask(
            f"Flint выполнил {completed} раундов работы с инструментами. "
            f"Задача ещё не завершена. Разрешить ещё до {batch_size} раундов?"
        )

    def _confirm(self, name, args):
        if ap.language == "en":
            body = args.get("command") or f"File: {args.get('path')}\n\n{str(args.get('content', ''))[:600]}"
            return self._ask(f"Allow Flint to run {name}?\n\n{body}")
        body = args.get("command") or f"Файл: {args.get('path')}\n\n{str(args.get('content', ''))[:600]}"
        return self._ask(f"Flint хочет выполнить «{name}»:\n\n{body}")

    def run(self):
        try:
            ans = brain.run_turn(self.session, self.mode,
                                 on_delta=lambda s: self.delta.emit(self.cid, s),
                                 on_tool=lambda d: self.tool.emit(self.cid, d),
                                 confirm=self._confirm, cancel=self.cancel,
                                 ask_continue=self._ask_continue)
            self.done.emit(self.cid, ans)
        except Exception as e:
            self.failed.emit(self.cid, f"{type(e).__name__}: {e}")


class App(QObject):
    def __init__(self, qapp: QApplication):
        super().__init__()
        self.qapp = qapp
        self.cfg = config.load()
        ap.configure(self.cfg)
        self.sessions = {cid: brain.ChatSession(cid, self.cfg) for cid in brain.CHAT_IDS}
        self.sessions["rp"].title = tr(brain.CHAT_TITLES["rp"])
        self.workers = {}
        self._old_workers = []      # завершающиеся потоки (чтобы не удалить их раньше времени)

        self.pet = PetWidget(self.cfg)
        self.window = ChatWindow(self.cfg, self.sessions)
        self.window.setWindowIcon(tanuki_icon())
        self.window.send_requested.connect(self.send)
        self.window.stop_requested.connect(self.stop)
        self.window.regen_requested.connect(self.regen)
        self.window.variant_requested.connect(self.variant)
        self.window.clear_requested.connect(self.clear)
        self.window.settings_requested.connect(self.open_settings)
        self.window.chat_opened.connect(self.mark_read)

        self.pet.clicked.connect(self.toggle_window)
        self.pet.menu_requested.connect(self.show_menu)
        self.pet.installEventFilter(self)

        self.menu = QMenu()
        self.menu_css = (
            "QMenu{background:#2a221e;color:#f3e6cc;border:1px solid #4a3b30;border-radius:8px;padding:4px}"
            "QMenu::item{padding:6px 18px;border-radius:6px}QMenu::item:selected{background:#e0913f;color:#1f1a17}")
        for text, fn in (("💬 Чаты", self.toggle_window), ("♥ Погладить", self.pet.pat),
                         ("💤 Офлайн / в сеть", self.toggle_presence),
                         ("⚙ Настройки", self.open_settings), ("✖ Выход", self.quit)):
            a = QAction(text, self.menu)
            a.setData(text)
            a.triggered.connect(fn)
            self.menu.addAction(a)

        current = self.cfg.get("outfit", "classic")
        if current not in OUTFITS:
            current = "classic"
        wardrobe = QAction("Костюмы…", self.menu)
        wardrobe.triggered.connect(self.change_outfit)
        wardrobe.setData(wardrobe.text())
        self.menu.insertAction(self.menu.actions()[2], wardrobe)
        self.style_menu()

        self.tray = QSystemTrayIcon(tanuki_icon(current))
        self.tray.setToolTip("Flint")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.messageClicked.connect(self.toggle_window)
        self.tray.show()

        self.presence = Presence(self)
        self.pinger = Pinger(self)
        self.window.refresh_all()
        self.presence.render()

        self.pet.show()
        if sys.platform == "win32":
            self.update_check = UpdateCheck(self)
        QTimer.singleShot(600, lambda: self.pet.say(tr("Привет! Я Flint 🍃 Кликни по мне!"), 5000))
        if not self.cfg["api_key"] and "localhost" not in self.cfg["api_base"]:
            QTimer.singleShot(1200, self.open_settings)

    def eventFilter(self, obj, ev):
        if obj is self.pet and ev.type() == QEvent.MouseButtonPress:
            self.presence.touch()
        return False

    # ---------- окно ----------
    def on_tray(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.toggle_window()

    @Slot()
    def toggle_window(self):
        w = self.window
        if w.isVisible() and not w.isMinimized() and w.isActiveWindow():
            w.hide()
            return
        self.presence.touch()
        if not w.isVisible():
            scr = QGuiApplication.screenAt(self.pet.geometry().center()) or QGuiApplication.primaryScreen()
            geo = scr.availableGeometry()
            x = self.pet.x() + self.pet.width() // 2 - w.width() // 2
            y = self.pet.y() - w.height() - 10
            w.move(max(geo.left(), min(x, geo.right() - w.width())), max(geo.top(), y))
        w.showNormal()
        w.raise_()
        w.activateWindow()
        self.mark_read(w.current)

    def show_menu(self, pos):
        self.menu.popup(pos)

    def toggle_presence(self):
        self.presence.toggle()

    def mark_read(self, cid):
        s = self.sessions.get(cid)
        if s is not None and s.unread and self.window.is_viewing(cid):
            s.unread = 0
            s.save()
        self.window.refresh_item(cid)

    def change_outfit(self):
        current = self.cfg.get("outfit", "classic")
        dialog = Wardrobe(current if current in OUTFITS else "classic")
        if dialog.exec():
            key = dialog.preview.key
            self.cfg["outfit"] = key
            self.pet.apply_cfg()
            self.pet.update()
            self.tray.setIcon(tanuki_icon(key))
            config.save(self.cfg)

    def style_menu(self):
        self.menu.setStyleSheet(ap.style(self.menu_css))
        for action in self.menu.actions():
            action.setText(tr(action.data()))

    def open_settings(self):
        old_greeting = self.cfg.get("rp_greeting")
        if SettingsDialog(self.cfg, self.window).exec():
            ap.configure(self.cfg)
            self.style_menu()
            self.sessions["rp"].title = tr(brain.CHAT_TITLES["rp"])
            self.window.apply_appearance()
            self.pet.bubble.apply_theme()
            self.pet.apply_cfg()
            rp = self.sessions["rp"]
            if (self.cfg.get("rp_greeting") != old_greeting and "rp" not in self.workers
                    and all(m.get("greeting") for m in rp.messages)):
                rp.messages = []
                rp.ensure_greeting()
                rp.save()
                self.window.views["rp"].render_all()
                self.window.refresh_item("rp")
            self.pet.say(tr("*встряхивается* Настройки применены!"), 2500)
        self.presence.render()

    def clear(self, cid):
        if cid in self.workers:
            return
        s = self.sessions[cid]
        if QMessageBox.question(self.window, "Flint", (f"Clear chat “{s.title}”?" if ap.language == "en" else f"Очистить чат «{s.title}»?")) == QMessageBox.Yes:
            s.clear()
            self.window.views[cid].render_all()
            self.window.refresh_item(cid)

    def quit(self):
        for w in list(self.workers.values()):
            w.cancel.cancel()
            w.event.set()
            w.wait(1500)
        self.qapp.quit()

    # ---------- ИИ ----------
    def start_worker(self, cid: str, mode: str):
        w = Worker(self.sessions[cid], mode)
        w.delta.connect(self.on_delta)
        w.tool.connect(self.on_tool)
        w.done.connect(self.on_done)
        w.failed.connect(self.on_failed)
        w.need_confirm.connect(self.on_confirm)
        self.workers[cid] = w
        view = self.window.views[cid]
        view.set_busy(True)
        view.begin_stream(replace_last=(mode == "regen"))
        self.window.refresh_item(cid)
        self.pet.set_busy("think")
        self.presence.render()
        w.start()

    def send(self, cid: str, text: str, attachments):
        if cid in self.workers:
            return
        self.presence.touch()
        self.pinger.reschedule()
        self.sessions[cid].add_user(text, list(attachments or []))
        self.window.views[cid].sync()
        self.pet.say(tr("Хмм… *задумчиво шевелит ушами*") if cid == "assistant" else tr("*придумывает ответ* 🎭"), 0)
        self.start_worker(cid, "reply")

    def regen(self, cid: str):
        if cid in self.workers or not self.sessions[cid].can_regenerate():
            return
        self.presence.touch()
        self.start_worker(cid, "regen")

    def variant(self, cid: str, step: int):
        if cid in self.workers:
            return
        if self.sessions[cid].switch_variant(step):
            self.window.views[cid].sync()
            self.window.refresh_item(cid)

    def stop(self, cid: str):
        w = self.workers.get(cid)
        if w is not None:
            w.cancel.cancel()
            self.window.views[cid].set_status(tr("останавливаю…"), True)

    def ping(self, cid: str):
        if not self.presence.online:
            self.presence.go_online()
        self.presence.offline_at = time.time() + random.uniform(120, 300)
        self.start_worker(cid, "ping")

    @Slot(str, str)
    def on_delta(self, cid: str, text: str):
        self.window.views[cid].update_stream(brain.clean_text(text))

    @Slot(str, str)
    def on_tool(self, cid: str, desc: str):
        view = self.window.views[cid]
        view.activity = "tool:" + desc
        view.sync()
        self.presence.render()
        self.pet.say("🔧 " + desc[:70], 0)

    @Slot(str, str)
    def on_confirm(self, cid: str, text: str):
        w = self.workers.get(cid)
        if w is None:
            return
        box = QMessageBox(QMessageBox.Question, tr("Flint просит разрешение"), text,
                          QMessageBox.Yes | QMessageBox.No, self.window)
        box.setWindowIcon(tanuki_icon())
        w.allowed = box.exec() == QMessageBox.Yes
        w.event.set()

    def _finish(self, cid: str):
        w = self.workers.pop(cid, None)
        self._old_workers = [x for x in self._old_workers if not x.isFinished()]
        if w is not None:
            self._old_workers.append(w)
        view = self.window.views[cid]
        view.end_stream()
        view.set_busy(False)
        view.sync()
        if not self.workers:
            self.pet.set_busy(None)
        return w

    @Slot(str, object)
    def on_done(self, cid: str, answer):
        w = self._finish(cid)
        mode = w.mode if w is not None else "reply"
        if answer:
            self._delivered(cid, answer, mode)
        self.window.refresh_item(cid)
        self.presence.render()

    @Slot(str, str)
    def on_failed(self, cid: str, err: str):
        w = self._finish(cid)
        mode = w.mode if w is not None else "reply"
        if mode == "ping":                      # модель недоступна — просто пишем готовую фразу
            text = random.choice(brain.FALLBACK_PINGS)
            self.sessions[cid].add_answer(text, ping=True)
            self.window.views[cid].sync()
            self._delivered(cid, text, mode)
        else:
            self.window.views[cid].add_error(err)
            self.pet.say(tr("*испуганно прижимает уши* Что-то пошло не так…"), 4000)
        self.window.refresh_item(cid)
        self.presence.render()

    def _delivered(self, cid: str, answer: str, mode: str):
        s = self.sessions[cid]
        viewing = self.window.is_viewing(cid)
        if not viewing and mode != "regen":
            s.unread += 1
            s.save()
        self.presence.touch()
        self.pet.set_busy("talk")
        self.pet.say(short_text(answer), 7000)
        QTimer.singleShot(3500, lambda: self.pet.busy == "talk" and self.pet.set_busy(None))
        if mode == "ping" or not self.window.isVisible():
            self.tray.showMessage(s.title, short_text(answer, 200), tanuki_icon(), 6000)


def first_launch():
    local = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    folder = Path(local) / "Flint" if local else config.APP_DIR
    marker = folder / "welcome-v1.accepted"
    cfg = config.load()
    ap.configure(cfg)
    accepted = marker.is_file()
    if accepted and cfg.get("language") in ("ru", "en") and cfg.get("theme") in ("dark", "light"):
        return True
    dialog = AppearanceDialog() if accepted else WelcomeDialog()
    if not dialog.exec() or (not accepted and not dialog.ack.isChecked()):
        return False
    cfg.update(dialog.options.values())
    ap.configure(cfg)
    try:
        config.save(cfg)
    except OSError as error:
        QMessageBox.warning(None, "Flint", str(error))
        return False
    if accepted:
        return True
    try:
        folder.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        QMessageBox.warning(None, "Flint", tr("Не удалось сохранить подтверждение. "
                            "При следующем запуске предупреждение появится снова."))
    return True


def main():
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    if not first_launch():
        return
    app = App(qapp)  # noqa: F841
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()