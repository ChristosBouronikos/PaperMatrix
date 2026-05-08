# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from papermatrix.core.ollama_manager import OllamaStatus


class SetupPanel(QWidget):
    install_requested = Signal()
    start_requested = Signal()
    check_requested = Signal()
    shutdown_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)

        group = QGroupBox("Setup")
        grid = QGridLayout(group)
        self.installed_label = QLabel("Not checked")
        self.running_label = QLabel("Not checked")
        self.version_label = QLabel("Not checked")
        self.warning_label = QLabel("")
        self.warning_label.setWordWrap(True)
        self.help_label = QLabel('After installation, reopen the app or click "Check again."')
        self.help_label.setWordWrap(True)

        grid.addWidget(QLabel("Ollama:"), 0, 0)
        grid.addWidget(self.installed_label, 0, 1)
        grid.addWidget(QLabel("Server:"), 1, 0)
        grid.addWidget(self.running_label, 1, 1)
        grid.addWidget(QLabel("Version:"), 2, 0)
        grid.addWidget(self.version_label, 2, 1)
        grid.addWidget(self.warning_label, 3, 0, 1, 2)
        grid.addWidget(self.help_label, 4, 0, 1, 2)

        button_row = QWidget()
        button_layout = QGridLayout(button_row)
        self.install_button = QPushButton("1) Install Ollama (once)")
        self.start_button = QPushButton("2) Start Ollama")
        self.check_button = QPushButton("Check again")
        self.check_button.setObjectName("checkAgainButton")
        self.shutdown_button = QPushButton("Unload all models and kill Ollama process")
        self.shutdown_button.setObjectName("shutdownOllamaButton")
        button_layout.addWidget(self.install_button, 0, 0)
        button_layout.addWidget(self.start_button, 0, 1)
        button_layout.addWidget(self.check_button, 0, 2)
        button_layout.addWidget(self.shutdown_button, 1, 0, 1, 3)

        layout.addWidget(group)
        layout.addWidget(button_row)
        layout.addStretch()

        self.install_button.clicked.connect(self.install_requested.emit)
        self.start_button.clicked.connect(self.start_requested.emit)
        self.check_button.clicked.connect(self.check_requested.emit)
        self.shutdown_button.clicked.connect(self.shutdown_requested.emit)

    def update_status(self, status: OllamaStatus) -> None:
        self.installed_label.setText("Installed" if status.installed else "Not installed")
        self.running_label.setText("Running" if status.running else "Not running")
        self.version_label.setText(status.version)
        self.warning_label.setText("; ".join(status.warnings))
        self.warning_label.setStyleSheet("color: #fab387;" if status.warnings else "")
