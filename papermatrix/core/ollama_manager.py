# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import json
import logging
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

import requests

from .schemas import VISION_MODELS
from .utils import open_url, open_visible_terminal, parse_version_tuple

logger = logging.getLogger(__name__)

OLLAMA_DOWNLOAD_URL = "https://ollama.com/download"
OLLAMA_API_BASE = "http://localhost:11434"
MIN_QWEN3_VL_VERSION = (0, 12, 7)


@dataclass
class OllamaStatus:
    installed: bool
    running: bool
    version: str = "Not detected"
    executable_path: str = ""
    installed_models: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class OllamaManager:
    def __init__(self, base_url: str = OLLAMA_API_BASE, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @staticmethod
    def is_vision_model(model_name: str) -> bool:
        return model_name in VISION_MODELS

    def executable_path(self) -> str:
        return shutil.which("ollama") or ""

    def version(self) -> str:
        executable = self.executable_path()
        if not executable:
            return "Not detected"
        try:
            result = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            text = (result.stdout or result.stderr).strip()
            return text or "Not detected"
        except Exception:
            logger.exception("Could not read Ollama version")
            return "Not detected"

    def is_server_running(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=3)
            return response.ok
        except requests.RequestException:
            return False

    def installed_models(self) -> List[str]:
        if not self.is_server_running():
            return []
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            response.raise_for_status()
            payload = response.json()
            return sorted(model.get("name", "") for model in payload.get("models", []) if model.get("name"))
        except Exception:
            logger.exception("Could not list Ollama models")
            return []

    def loaded_models(self) -> List[str]:
        if not self.is_server_running():
            return []
        try:
            response = requests.get(f"{self.base_url}/api/ps", timeout=10)
            response.raise_for_status()
            payload = response.json()
            return sorted(model.get("name", "") for model in payload.get("models", []) if model.get("name"))
        except Exception:
            logger.exception("Could not list loaded Ollama models")
            return []

    def check_status(self, selected_model: str = "") -> OllamaStatus:
        executable = self.executable_path()
        installed = bool(executable)
        running = self.is_server_running()
        version_text = self.version() if installed else "Not detected"
        warnings: List[str] = []
        if selected_model.startswith("qwen3-vl") and installed:
            if parse_version_tuple(version_text) < MIN_QWEN3_VL_VERSION:
                warnings.append("Qwen3-VL requires Ollama 0.12.7 or newer.")
        status = OllamaStatus(
            installed=installed,
            running=running,
            version=version_text,
            executable_path=executable,
            installed_models=self.installed_models() if running else [],
            warnings=warnings,
        )
        logger.info("Ollama status: installed=%s running=%s version=%s", installed, running, version_text)
        return status

    def install_ollama(self) -> Literal["already_installed", "opened_terminal", "opened_download"]:
        if self.executable_path():
            return "already_installed"
        system = platform.system()
        if system == "Darwin":
            command = (
                "if command -v ollama >/dev/null 2>&1; then "
                "echo 'Ollama is already installed.'; ollama --version; "
                "elif command -v brew >/dev/null 2>&1; then "
                "brew install --cask ollama; "
                "else "
                "echo 'Homebrew was not found. Opening the Ollama installer page instead.'; "
                f"open {OLLAMA_DOWNLOAD_URL}; "
                "fi"
            )
        elif system == "Windows":
            command = (
                "if (Get-Command ollama -ErrorAction SilentlyContinue) { "
                "Write-Host 'Ollama is already installed.'; ollama --version "
                "} else { irm https://ollama.com/install.ps1 | iex }"
            )
        else:
            command = "curl -fsSL https://ollama.com/install.sh | sh"
        opened = open_visible_terminal(command, "Install Ollama")
        if not opened:
            open_url(OLLAMA_DOWNLOAD_URL)
            return "opened_download"
        return "opened_terminal"

    def start_server(self) -> bool:
        if self.is_server_running():
            return True
        executable = self.executable_path()
        if not executable:
            return False
        try:
            subprocess.Popen(
                [executable, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
            )
            for _ in range(20):
                time.sleep(0.5)
                if self.is_server_running():
                    return True
        except Exception:
            logger.exception("Could not start Ollama server")
        return self.is_server_running()

    def pull_model(self, model_name: str) -> bool:
        executable = self.executable_path() or "ollama"
        command = f"{executable} pull {model_name}"
        return open_visible_terminal(command, f"Download {model_name}")

    def unload_model(self, model_name: str) -> bool:
        if not model_name or not self.is_server_running():
            return False
        unloaded = False
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={"model": model_name, "prompt": "", "stream": False, "keep_alive": 0},
                timeout=30,
            )
            unloaded = response.ok
        except Exception:
            logger.exception("Could not unload Ollama model via API: %s", model_name)

        executable = self.executable_path()
        if executable:
            try:
                result = subprocess.run(
                    [executable, "stop", model_name],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                unloaded = unloaded or result.returncode == 0
            except Exception:
                logger.exception("Could not stop Ollama model via CLI: %s", model_name)
        return unloaded

    def unload_loaded_models(self) -> List[str]:
        unloaded: List[str] = []
        for model_name in self.loaded_models():
            if self.unload_model(model_name):
                unloaded.append(model_name)
        if unloaded:
            logger.info("Unloaded Ollama models from memory: %s", unloaded)
        return unloaded

    def stop_server_processes(self) -> bool:
        stopped = False
        system = platform.system()
        commands: List[List[str]]
        if system == "Windows":
            commands = [
                ["taskkill", "/F", "/IM", "ollama.exe"],
                ["taskkill", "/F", "/IM", "Ollama.exe"],
            ]
        elif system == "Darwin":
            commands = [
                ["pkill", "-f", "ollama"],
                ["killall", "Ollama"],
            ]
        else:
            commands = [["pkill", "-f", "ollama"]]

        for command in commands:
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
                stopped = stopped or result.returncode == 0
            except FileNotFoundError:
                continue
            except Exception:
                logger.exception("Could not run Ollama shutdown command: %s", command)
        return stopped

    def shutdown(self) -> tuple[List[str], bool]:
        unloaded = self.unload_loaded_models()
        stopped = self.stop_server_processes()
        logger.info("Ollama shutdown complete: unloaded=%s stopped_processes=%s", unloaded, stopped)
        return unloaded, stopped

    def chat(
        self,
        model_name: str,
        messages: List[Dict[str, Any]],
        *,
        response_format: Optional[str] = "json",
        temperature: float = 0.0,
        context_length: Optional[int] = None,
        timeout: Optional[int] = None,
    ) -> str:
        options: Dict[str, Any] = {"temperature": temperature}
        if context_length:
            options["num_ctx"] = int(context_length)
        payload: Dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        if response_format:
            payload["format"] = response_format
        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=timeout or self.timeout,
        )
        response.raise_for_status()
        data = response.json()
        content = data.get("message", {}).get("content", "")
        return str(content)

    def test_model(self, model_name: str) -> tuple[bool, str]:
        if not self.is_server_running():
            return False, "Ollama server is not running."
        try:
            content = self.chat(
                model_name,
                [
                    {
                        "role": "system",
                        "content": "Return valid JSON only.",
                    },
                    {
                        "role": "user",
                        "content": 'Return the word READY as JSON: {"status":"READY"}',
                    },
                ],
                response_format="json",
                timeout=45,
            )
            payload = json.loads(content)
            if payload.get("status") == "READY":
                return True, "Model is ready."
            return False, f"Unexpected model response: {content[:200]}"
        except Exception as exc:
            logger.exception("Model test failed for %s", model_name)
            return False, f"Model test failed: {exc}"
