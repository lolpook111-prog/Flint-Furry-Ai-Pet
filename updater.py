"""Check the official Flint release once per app launch on Windows."""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import requests
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                               QProgressBar, QPushButton, QVBoxLayout)

import appearance as ap
from pet import tanuki_icon
from ui import STYLE

VERSION = "1.2"
REPO = "lolpook111-prog/Flint-Furry-Ai-Pet"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
MAX_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    size: int
    digest: str


def version_tuple(version):
    if not re.fullmatch(r"v?\d{1,6}\.\d{1,6}(?:\.\d{1,6})?", version):
        return ()
    parts = version.lstrip("v").split(".")
    return tuple(map(int, parts + ["0"] * (3 - len(parts))))


def newer_release(data):
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    tag = str(data.get("tag_name"))
    if version_tuple(tag) <= version_tuple(VERSION):
        return None
    version = tag.lstrip("v")
    for asset in data.get("assets") or []:
        if not isinstance(asset, dict) or asset.get("state") != "uploaded":
            continue
        name = asset.get("name")
        if name not in ("Flint.exe", f"Flint-{version}-Windows-x64.exe", "Flint-Windows-x64.exe"):
            continue
        url = f"{RELEASES}/download/{tag}/{name}"
        digest = str(asset.get("digest"))
        size = asset.get("size")
        if (asset.get("browser_download_url") == url and isinstance(size, int)
                and 0 < size <= MAX_BYTES and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
            return Release(version, url, size, digest[7:])
    return None


def check():
    with requests.get(API, timeout=(4, 6), allow_redirects=False) as response:
        if response.status_code == 200:
            return newer_release(response.json())
    return None


def download(release, target, progress, cancelled):
    target.parent.mkdir(exist_ok=True, parents=True)
    digest = hashlib.sha256()
    file = tempfile.NamedTemporaryFile(dir=target.parent, prefix="Flint-", suffix=".part",
                                     delete=False)
    staged = Path(file.name)
    try:
        with file, requests.get(release.url, stream=True, timeout=(8, 30)) as response:
            origin = urlsplit(response.url)
            if (response.status_code != 200 or origin.scheme != "https" or origin.hostname not in
                    ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")):
                raise ValueError("Unexpected download source")
            last_percent = -1
            for block in response.iter_content(256 * 1024):
                if cancelled.is_set():
                    raise InterruptedError
                if file.tell() + len(block) > release.size:
                    raise ValueError("Unexpected file size")
                file.write(block)
                digest.update(block)
                percent = file.tell() * 100 // release.size
                if percent != last_percent:
                    progress(percent)
                    last_percent = percent
            if file.tell() != release.size or digest.hexdigest() != release.digest:
                raise ValueError("Incorrect SHA-256")
        return staged
    except Exception:
        staged.unlink(missing_ok=True)
        raise


def install(staged, target):
    # Windows permits renaming an active EXE. Keep its old contents beside the new version.
    backup = target.with_suffix(".previous.exe")
    existing = target.exists()
    if existing:
        os.replace(target, backup)
    try:
        os.replace(staged, target)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([str(target)], cwd=target.parent, env=env)
    except OSError:
        if existing:
            os.replace(backup, target)
        raise


class UpdateDialog(QDialog):
    def __init__(self, release):
        super().__init__()
        self.setWindowTitle("Flint")
        self.setWindowIcon(tanuki_icon())
        self.setStyleSheet(ap.style(STYLE + """
            #Headline { font-size: 19px; font-weight: bold; color: #ffd59a; }
            QProgressBar { background: #3a2f28; border-radius: 4px; }
            QProgressBar::chunk { background: #e0913f; border-radius: 4px; }
        """))
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)
        row = QHBoxLayout()
        portrait = QLabel()
        portrait.setPixmap(tanuki_icon().pixmap(84, 102))
        row.addWidget(portrait)
        copy = QVBoxLayout()
        self.en = ap.language == "en"
        heading = f"Flint {release.version} is available" if self.en else f"Доступна версия Flint {release.version}"
        copy.addWidget(QLabel(heading, objectName="Headline"))
        size = round(release.size / 1_000_000)
        self.message = QLabel(
            f"Your version ({VERSION}) is out of date. Download the update ({size} MB) and restart Flint?"
            if self.en else f"Ваша версия {VERSION} устарела. Скачать обновление ({size} МБ) и перезапустить Flint?")
        self.message.setWordWrap(True)
        copy.addWidget(self.message)
        row.addLayout(copy, 1)
        layout.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(8)
        self.bar.setTextVisible(False)
        self.bar.hide()
        layout.addWidget(self.bar)
        buttons = QHBoxLayout()
        self.decline = QPushButton("No thanks" if self.en else "Нет, спасибо")
        self.decline.clicked.connect(self.reject)
        self.accept_update = QPushButton("Install latest version" if self.en else "Установить актуальную версию",
                                         objectName="Send")
        self.accept_update.setAutoDefault(False)
        buttons.addWidget(self.decline)
        buttons.addWidget(self.accept_update)
        layout.addLayout(buttons)
        self.decline.setFocus()


class UpdateCheck(QObject):
    available = Signal(object)
    progress = Signal(int)
    ready = Signal(object)

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.cancelled = threading.Event()
        self.dialog = None
        self.available.connect(self.offer, Qt.QueuedConnection)
        self.ready.connect(self.finish, Qt.QueuedConnection)
        self.app.qapp.aboutToQuit.connect(self.cancelled.set)
        QTimer.singleShot(2000, self.start)

    def start(self):
        threading.Thread(target=self.lookup, daemon=True).start()

    def lookup(self):
        try:
            release = check()
        except (requests.RequestException, ValueError):
            return
        if release and not self.cancelled.is_set():
            self.available.emit(release)

    def busy(self):
        return self.app.workers or any(v.input.toPlainText() or v.attachments
                                       for v in self.app.window.views.values())

    def offer(self, release):
        if self.cancelled.is_set():
            return
        if self.busy() or QApplication.activeModalWidget() or QApplication.activePopupWidget():
            QTimer.singleShot(3000, lambda: self.offer(release))
            return
        self.release = release
        self.dialog = UpdateDialog(release)
        self.dialog.setWindowModality(Qt.ApplicationModal)
        self.dialog.rejected.connect(self.cancelled.set)
        self.dialog.accept_update.clicked.connect(self.begin)
        self.progress.connect(self.dialog.bar.setValue)
        self.dialog.show()
        self.dialog.raise_()

    def begin(self):
        dialog = self.dialog
        dialog.accept_update.hide()
        dialog.decline.setText("Cancel" if dialog.en else "Отмена")
        dialog.bar.show()
        dialog.message.setText("Downloading and verifying…" if dialog.en else "Загрузка и проверка файла…")
        self.target = (Path(sys.executable) if getattr(sys, "frozen", False)
                       else Path.home() / ".flint" / "bin" / "Flint.exe")
        threading.Thread(target=self.fetch, daemon=True).start()

    def fetch(self):
        try:
            staged = download(self.release, self.target, self.progress.emit, self.cancelled)
        except (OSError, ValueError, requests.RequestException):
            staged = None
        if self.cancelled.is_set():
            if staged:
                staged.unlink(missing_ok=True)
            return
        self.ready.emit(staged)

    def finish(self, staged):
        if self.cancelled.is_set():
            if staged:
                staged.unlink(missing_ok=True)
            return
        if staged and self.busy():
            QTimer.singleShot(1000, lambda: self.finish(staged))
            return
        if staged:
            try:
                install(staged, self.target)
            except OSError:
                staged.unlink(missing_ok=True)
            else:
                self.dialog.accept()
                self.app.quit()
                return
        dialog = self.dialog
        dialog.bar.hide()
        dialog.decline.setText("Close" if dialog.en else "Закрыть")
        error = "Update failed. Download Flint manually" if dialog.en else "Обновить не удалось. Скачать Flint вручную"
        dialog.message.setOpenExternalLinks(True)
        dialog.message.setText(f'{error} — <a href="{RELEASES}/latest">GitHub</a>.')
