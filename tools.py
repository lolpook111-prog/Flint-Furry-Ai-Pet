"""Инструменты, которыми Flint управляет компьютером."""
import html
import json
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

import requests

IS_WIN = os.name == "nt"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Flint/1.0"}
MAX_OUT = 12000


def _p(path: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(path or ".")))


def _cut(s: str, n: int = MAX_OUT) -> str:
    return s if len(s) <= n else s[:n] + f"\n...[обрезано, всего {len(s)} символов]"


def run_command(command: str, timeout: int = 120, cwd: str = "") -> str:
    workdir = str(_p(cwd)) if cwd else str(Path.home())
    try:
        if IS_WIN:
            args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                    "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; " + command]
            r = subprocess.run(args, capture_output=True, timeout=timeout, cwd=workdir,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            shell = "/bin/bash" if Path("/bin/bash").exists() else None
            r = subprocess.run(command, shell=True, capture_output=True, timeout=timeout,
                               cwd=workdir, executable=shell)
    except subprocess.TimeoutExpired:
        return f"Ошибка: команда не завершилась за {timeout} c (для GUI-программ используй open_target)"
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    res = f"exit code: {r.returncode}\n"
    if out.strip():
        res += f"STDOUT:\n{out}\n"
    if err.strip():
        res += f"STDERR:\n{err}\n"
    return _cut(res)


def read_file(path: str) -> str:
    return _cut(_p(path).read_text(encoding="utf-8", errors="replace"), 20000)


def write_file(path: str, content: str, append: bool = False) -> str:
    p = _p(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a" if append else "w", encoding="utf-8") as f:
        f.write(content)
    return f"OK: записано {len(content)} символов в {p}"


def list_dir(path: str = "~") -> str:
    p = _p(path)
    items = []
    for e in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:300]:
        if e.is_dir():
            items.append(f"[DIR]  {e.name}")
        else:
            try:
                size = e.stat().st_size
            except OSError:
                size = -1
            items.append(f"       {e.name}  ({size} B)")
    return f"{p}:\n" + "\n".join(items) if items else f"{p}: пусто"


def open_target(target: str) -> str:
    """Открыть URL / файл / папку или запустить программу, не дожидаясь её закрытия."""
    if re.match(r"^https?://", target):
        webbrowser.open(target)
        return f"Открыл в браузере: {target}"
    p = _p(target)
    if p.exists():
        if IS_WIN:
            os.startfile(str(p))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return f"Открыл: {p}"
    kwargs = {"shell": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if IS_WIN:
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        target = f'start "" {target}'
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(target, **kwargs)
    return f"Запустил: {target}"


def web_search(query: str, max_results: int = 6) -> str:
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS
    res = list(DDGS().text(query, max_results=max_results))
    if not res:
        return "Ничего не найдено"
    return "\n\n".join(f"{r.get('title')}\n{r.get('href')}\n{r.get('body')}" for r in res)


def fetch_url(url: str) -> str:
    r = requests.get(url, headers=UA, timeout=20)
    r.encoding = r.apparent_encoding or r.encoding
    t = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", r.text)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return _cut(t, 10000)


FUNCS = {
    "run_command": run_command, "read_file": read_file, "write_file": write_file,
    "list_dir": list_dir, "open_target": open_target, "web_search": web_search,
    "fetch_url": fetch_url,
}

# эти действия требуют подтверждения (если включено в настройках)
NEEDS_CONFIRM = {"run_command", "write_file"}


def _fn(name, desc, props, required):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}


S = {"type": "string"}
TOOLS_SCHEMA = [
    _fn("run_command", "Выполнить команду в терминале (PowerShell на Windows, bash на Linux/macOS). Возвращает вывод.",
        {"command": S, "cwd": {"type": "string", "description": "рабочая папка (необязательно)"},
         "timeout": {"type": "integer", "description": "секунды, по умолчанию 120"}}, ["command"]),
    _fn("read_file", "Прочитать текстовый файл.", {"path": S}, ["path"]),
    _fn("write_file", "Создать/перезаписать файл (или дописать при append=true).",
        {"path": S, "content": S, "append": {"type": "boolean"}}, ["path", "content"]),
    _fn("list_dir", "Показать содержимое папки.", {"path": S}, ["path"]),
    _fn("open_target", "Открыть URL в браузере, файл/папку или запустить программу (например 'notepad', 'calc', 'steam').",
        {"target": S}, ["target"]),
    _fn("web_search", "Поиск в интернете (DuckDuckGo).", {"query": S, "max_results": {"type": "integer"}}, ["query"]),
    _fn("fetch_url", "Скачать страницу и вернуть её текст.", {"url": S}, ["url"]),
]


def execute_tool(name: str, args: dict) -> str:
    fn = FUNCS.get(name)
    if not fn:
        return f"Неизвестный инструмент {name}"
    try:
        return str(fn(**args))
    except Exception as e:
        return f"Ошибка {type(e).__name__}: {e}"


def describe(name: str, args: dict) -> str:
    main = (args.get("command") or args.get("path") or args.get("target") or args.get("query")
            or args.get("url") or json.dumps(args, ensure_ascii=False))
    return f"{name}: {main}"