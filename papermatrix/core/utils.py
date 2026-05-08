# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional


LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


def app_root() -> Path:
    return Path(__file__).resolve().parents[1]


def setup_logging() -> Path:
    log_dir = app_root() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "papermatrix.log"
    logging.basicConfig(
        level=logging.INFO,
        format=LOG_FORMAT,
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return log_path


def timestamp_for_filename() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_url(url: str) -> None:
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.Popen(["open", url])
            return
        if system == "Windows":
            os.startfile(url)  # type: ignore[attr-defined]
            return
        opener = shutil.which("xdg-open")
        if opener:
            subprocess.Popen([opener, url])
            return
    except Exception:
        logging.getLogger(__name__).exception("Could not open URL with OS opener")
    webbrowser.open(url)


def open_path(path: Path) -> None:
    path = Path(path)
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", str(path)])
    elif system == "Windows":
        os.startfile(str(path))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(path)])


def open_visible_terminal(command: str, title: str = "PaperMatrix") -> bool:
    system = platform.system()
    try:
        if system == "Darwin":
            terminal_command = (
                f"printf '\\033]0;{title}\\007'; "
                f"echo 'PaperMatrix is running: {command}'; "
                f"{command}; "
                "echo; echo 'Command finished. You can close this window.'; "
                "exec $SHELL -l"
            )
            script = (
                'tell application "Terminal"\n'
                "activate\n"
                f"do script {json.dumps(terminal_command)}\n"
                "end tell"
            )
            subprocess.Popen(
                ["osascript", "-e", script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        if system == "Windows":
            powershell_command = (
                f"$Host.UI.RawUI.WindowTitle = {json.dumps(title)}; "
                f"Write-Host 'PaperMatrix is running: {command}'; "
                f"{command}; "
                "Write-Host ''; "
                "Write-Host 'Command finished. You can close this window.'"
            )
            subprocess.Popen(
                [
                    "cmd",
                    "/c",
                    "start",
                    title,
                    "powershell",
                    "-NoExit",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    powershell_command,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        terminal = shutil.which("x-terminal-emulator") or shutil.which("gnome-terminal") or shutil.which("konsole")
        if terminal:
            if "gnome-terminal" in terminal:
                subprocess.Popen([terminal, "--", "sh", "-lc", command])
            else:
                subprocess.Popen([terminal, "-e", "sh", "-lc", command])
            return True
    except Exception:
        logging.getLogger(__name__).exception("Could not open visible terminal for %s", title)
    return False


def first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def parse_version_tuple(version_text: str) -> tuple[int, int, int]:
    parts = []
    for token in version_text.replace("ollama version", "").replace("v", "").split():
        if any(char.isdigit() for char in token):
            cleaned = "".join(char if char.isdigit() or char == "." else "" for char in token)
            if cleaned:
                parts = cleaned.split(".")
                break
    numbers = []
    for part in parts[:3]:
        try:
            numbers.append(int(part))
        except ValueError:
            numbers.append(0)
    while len(numbers) < 3:
        numbers.append(0)
    return tuple(numbers[:3])  # type: ignore[return-value]


def truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0] + "\n[Truncated for model context]"


def join_warnings(warnings: Iterable[str]) -> str:
    unique = []
    for warning in warnings:
        warning = str(warning).strip()
        if warning and warning not in unique:
            unique.append(warning)
    return "; ".join(unique)
