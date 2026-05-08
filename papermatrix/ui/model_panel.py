# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from papermatrix.core.schemas import MODEL_OPTIONS


MODEL_HELP = {
    "gemma4:e2b": "fastest, lighter, suitable for smaller computers",
}


class ModelPanel(QWidget):
    check_models_requested = Signal()
    pull_requested = Signal(str)
    delete_requested = Signal(str)
    test_requested = Signal(str)
    model_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        group = QGroupBox("Model")
        group_layout = QVBoxLayout(group)

        self.model_combo = QComboBox()
        self.model_combo.addItems(MODEL_OPTIONS)
        self.model_combo.setCurrentText("gemma4:e2b")
        self.helper_label = QLabel()
        self.helper_label.setWordWrap(True)
        self.installed_models = QTextEdit()
        self.installed_models.setReadOnly(True)
        self.installed_models.setMaximumHeight(90)

        self.check_models_button = QPushButton("Check installed models")
        self.pull_button = QPushButton("3) Download selected model")
        self.delete_button = QPushButton("Delete selected downloaded model")
        self.delete_button.setObjectName("deleteModelButton")
        self.test_button = QPushButton("Test selected model")

        group_layout.addWidget(QLabel("Selected Ollama model"))
        group_layout.addWidget(self.model_combo)
        group_layout.addWidget(self.helper_label)
        group_layout.addWidget(self.check_models_button)
        group_layout.addWidget(self.pull_button)
        group_layout.addWidget(self.delete_button)
        group_layout.addWidget(self.test_button)
        group_layout.addWidget(QLabel("Installed models"))
        group_layout.addWidget(self.installed_models)
        layout.addWidget(group)
        layout.addStretch()

        self.model_combo.currentTextChanged.connect(self._on_model_changed)
        self.check_models_button.clicked.connect(self.check_models_requested.emit)
        self.pull_button.clicked.connect(lambda: self.pull_requested.emit(self.selected_model()))
        self.delete_button.clicked.connect(lambda: self.delete_requested.emit(self.selected_model()))
        self.test_button.clicked.connect(lambda: self.test_requested.emit(self.selected_model()))
        self._on_model_changed(self.selected_model())

    def selected_model(self) -> str:
        return self.model_combo.currentText()

    def set_installed_models(self, models: list[str]) -> None:
        self.installed_models.setPlainText("\n".join(models) if models else "No installed models detected.")

    def _on_model_changed(self, model_name: str) -> None:
        self.helper_label.setText(f"{model_name}: {MODEL_HELP.get(model_name, '')}")
        self.model_changed.emit(model_name)
