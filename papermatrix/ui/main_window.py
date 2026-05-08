# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import requests
from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from papermatrix.core.duplicate_detector import DuplicateDetector, DuplicateMatch
from papermatrix.core.ollama_manager import OllamaManager
from papermatrix.core.paper_analyzer import AnalysisError, PaperAnalyzer
from papermatrix.core.pdf_extractor import PDFExtractor
from papermatrix.core.schemas import PaperRow
from papermatrix.core.spreadsheet_manager import OutputTargets, SpreadsheetManager
from papermatrix.core.utils import compute_sha256, join_warnings, open_path
from papermatrix.ui.file_panel import FileInputPanel, SettingsPanel
from papermatrix.ui.model_panel import ModelPanel
from papermatrix.ui.processing_panel import ProcessingPanel
from papermatrix.ui.setup_panel import SetupPanel

logger = logging.getLogger(__name__)


@dataclass
class ProcessingSettings:
    folder: Path
    pdf_paths: List[Path]
    model_name: str
    output_format: str
    output_name: str
    update_existing: bool
    duplicate_behavior: str
    summary_length: str
    context_length: int
    output_columns: List[str]


class PaperProcessingWorker(QObject):
    progress = Signal(str, str, str, int, str, str)
    batch_progress = Signal(int, int, str)
    log = Signal(str)
    user_error = Signal(str, str)
    failed = Signal(str, str)
    finished = Signal(list)
    duplicate_prompt = Signal(object, object, object)

    def __init__(self, settings: ProcessingSettings):
        super().__init__()
        self.settings = settings
        self._cancel_requested = False
        self._duplicate_decision: Optional[bool] = None

    @Slot()
    def run(self) -> None:
        output_paths: List[str] = []
        manager = SpreadsheetManager(self.settings.folder, self.settings.output_name)
        targets = manager.targets_for(
            self.settings.output_format,
            prefer_existing_xlsx=self.settings.update_existing,
        )
        rows: List[Dict[str, str]] = []
        try:
            rows = manager.load_existing_rows(targets)
        except Exception as exc:
            self.log.emit(f"Could not load existing output file: {exc}")
            logger.exception("Could not load existing output")

        detector = DuplicateDetector(rows)
        ollama = OllamaManager()
        analyzer = PaperAnalyzer(ollama, self.settings.model_name, self.settings.context_length)
        extractor = PDFExtractor()
        backup_needed = True
        processed_count = 0
        total_count = len(self.settings.pdf_paths)

        for pdf_index, pdf_path in enumerate(self.settings.pdf_paths, start=1):
            if self._cancel_requested:
                self.log.emit("Processing canceled. Completed rows already written remain saved.")
                break

            started = time.monotonic()
            warnings: List[str] = []
            self.batch_progress.emit(processed_count, total_count, f"Processing {pdf_index} of {total_count}: {pdf_path.name}")
            self._emit_progress(pdf_path, "Extracting text", "Reading PDF", 0, "", started)
            try:
                extracted = extractor.extract(pdf_path)
                warnings.extend(extracted.warnings)
                self._emit_progress(
                    pdf_path,
                    "Extracting references",
                    "Locating references section",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )
                self._emit_progress(
                    pdf_path,
                    "Detecting metadata",
                    "Extracted text and sections",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )

                self._emit_progress(
                    pdf_path,
                    "Summarizing",
                    "Calling local Ollama model",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )
                result = analyzer.analyze(extracted, self.settings.summary_length)
                warnings.extend(result.warnings)
                row = result.row.full_dict()
                output_row = self._output_row(row)

                self._emit_progress(
                    pdf_path,
                    "Validating output",
                    "Checking duplicates",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )
                duplicate = detector.find_duplicate(row)
                action = self._duplicate_action(row, duplicate)
                if action == "skip":
                    self.log.emit(f"Skipped duplicate: {pdf_path.name}")
                    logger.info("Duplicate skipped for %s: %s", pdf_path, duplicate)
                    processed_count += 1
                    self.batch_progress.emit(processed_count, total_count, f"Skipped duplicate: {pdf_path.name}")
                    self._emit_progress(
                        pdf_path,
                        "Skipped duplicate",
                        duplicate.reason if duplicate else "Duplicate",
                        extracted.page_count,
                        join_warnings(warnings),
                        started,
                    )
                    continue

                if action == "update" and duplicate is not None:
                    merged = dict(rows[duplicate.index])
                    merged.update(output_row)
                    rows[duplicate.index] = merged
                    self.log.emit(f"Updated duplicate row for {pdf_path.name}")
                else:
                    rows.append(output_row)
                    self.log.emit(f"Added row for {pdf_path.name}")

                detector.update_rows(rows)
                self._emit_progress(
                    pdf_path,
                    "Writing row",
                    "Saving output file",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )
                output_paths = [
                    str(path)
                    for path in manager.write_rows(
                        rows,
                        targets,
                        self.settings.output_columns,
                        create_backup=backup_needed,
                    )
                ]
                backup_needed = False
                processed_count += 1
                self.batch_progress.emit(processed_count, total_count, f"Completed {pdf_index} of {total_count}: {pdf_path.name}")
                self._emit_progress(
                    pdf_path,
                    "Completed",
                    "Saved",
                    extracted.page_count,
                    join_warnings(warnings),
                    started,
                )
            except Exception as exc:
                message = self._error_message(exc)
                logger.exception("Processing failed for %s", pdf_path)
                self.failed.emit(str(pdf_path), message)
                self.log.emit(f"Failed: {pdf_path.name}: {message}")
                failed_row = self._failed_row(pdf_path, message)
                rows.append(self._output_row(failed_row.full_dict()))
                detector.update_rows(rows)
                try:
                    output_paths = [
                        str(path)
                        for path in manager.write_rows(
                            rows,
                            targets,
                            self.settings.output_columns,
                            create_backup=backup_needed,
                        )
                    ]
                    backup_needed = False
                except Exception as write_exc:
                    logger.exception("Could not write failed row for %s", pdf_path)
                    message = (
                        "Could not save the output file. Close it if it is open in Excel, "
                        "or choose a folder where you have permission to write."
                    )
                    self.user_error.emit("Output file not saved", message)
                    self.log.emit(f"{message} Technical detail: {write_exc}")
                processed_count += 1
                self.batch_progress.emit(processed_count, total_count, f"Failed {pdf_index} of {total_count}: {pdf_path.name}")
                self._emit_progress(pdf_path, "Failed", message, 0, message, started)
            try:
                ollama.unload_model(self.settings.model_name)
            except Exception as unload_exc:
                logger.warning("Could not explicitly unload model after PDF: %s", unload_exc)

        self.finished.emit(output_paths)

    def cancel(self) -> None:
        self._cancel_requested = True

    def set_duplicate_decision(self, replace: bool) -> None:
        self._duplicate_decision = replace

    def _output_row(self, row: Dict[str, str]) -> Dict[str, str]:
        output_row = {column: row.get(column, "") for column in self.settings.output_columns}
        if "file_hash" not in output_row:
            output_row["file_hash"] = row.get("file_hash", "")
        return output_row

    def _duplicate_action(self, row: Dict[str, str], duplicate: Optional[DuplicateMatch]) -> str:
        if duplicate is None:
            return "add"
        if self.settings.duplicate_behavior == "Update existing row if duplicate found":
            return "update"
        if self.settings.duplicate_behavior == "Ask before replacing duplicate":
            self._duplicate_decision = None
            self.duplicate_prompt.emit(row, duplicate, self)
            while self._duplicate_decision is None and not self._cancel_requested:
                time.sleep(0.1)
            return "update" if self._duplicate_decision else "skip"
        return "skip"

    def _error_message(self, exc: Exception) -> str:
        if isinstance(exc, requests.exceptions.Timeout) or "Read timed out" in str(exc):
            return (
                "Ollama did not finish the model response before the timeout. "
                "Try the same file again, use Concise or Standard summary length, lower Model context, "
                "or use a smaller model."
            )
        exc_str = str(exc)
        if "Ollama server error" in exc_str and "500" in exc_str:
            return (
                "Ollama server error (500). This usually means:\n"
                "1. Ollama process crashed - Try restarting Ollama\n"
                "2. Out of memory - Try closing other apps or switching to a smaller model\n"
                "3. Model issue - Try testing or reinstalling the model\n"
                f"\nDetails: {exc_str[:200]}"
            )
        return exc_str

    def _failed_row(self, pdf_path: Path, message: str) -> PaperRow:
        file_hash = ""
        try:
            file_hash = compute_sha256(pdf_path)
        except Exception:
            file_hash = ""
        return PaperRow(
            authors_apa_short="Unknown author",
            paper_title=pdf_path.stem,
            year="Not detected",
            doi="",
            journal_or_source="Not detected",
            methodology="Not reported in the extracted text",
            participants="Not reported in the extracted text",
            tools_or_instruments="Not reported in the extracted text",
            data_analysis_methods="Not reported in the extracted text",
            main_findings="Not reported in the extracted text",
            detailed_paper_summary="Processing failed before a reliable summary could be created.",
            important_references="References section not reliably detected.",
            keywords="",
            pdf_filename=pdf_path.name,
            pdf_path=str(pdf_path),
            extraction_status="failed",
            notes_or_warnings=message,
            file_hash=file_hash,
        )

    def _emit_progress(
        self,
        pdf_path: Path,
        status: str,
        step: str,
        pages: int,
        warnings: str,
        started: float,
    ) -> None:
        elapsed = f"{time.monotonic() - started:.1f}s"
        self.progress.emit(str(pdf_path), status, step, pages, warnings, elapsed)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PaperMatrix")
        self.resize(1180, 780)
        self.ollama = OllamaManager()
        self.selected_folder: Optional[Path] = None
        self.output_paths: List[Path] = []
        self.worker: Optional[PaperProcessingWorker] = None
        self.worker_thread: Optional[QThread] = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 12, 16, 8)

        # Header
        header_row = QHBoxLayout()
        title = QLabel("PaperMatrix")
        title.setObjectName("appTitle")
        credit = QLabel("by Bouronikos Christos")
        credit.setObjectName("appCredit")
        header_row.addWidget(title)
        header_row.addWidget(credit)
        header_row.addStretch()

        subtitle = QLabel("Local Research Paper Summarizer & Literature Matrix Builder")
        subtitle.setObjectName("appSubtitle")
        layout.addLayout(header_row)
        layout.addWidget(subtitle)
        layout.addSpacing(6)

        self.tabs = QTabWidget()
        self.tabs.setElideMode(Qt.ElideNone)
        layout.addWidget(self.tabs)

        # Tab 1: Setup (merged setup + model + files + settings)
        setup_page = QWidget()
        setup_outer = QVBoxLayout(setup_page)
        setup_outer.setContentsMargins(0, 0, 0, 0)

        # Top row: Ollama setup + Model
        top_split = QSplitter()
        self.setup_panel = SetupPanel()
        self.model_panel = ModelPanel()
        top_split.addWidget(self.setup_panel)
        top_split.addWidget(self.model_panel)
        setup_outer.addWidget(top_split, 1)

        # Bottom row: Files + Settings
        bottom_split = QSplitter()
        self.file_panel = FileInputPanel()
        self.settings_panel = SettingsPanel()
        bottom_split.addWidget(self.file_panel)
        bottom_split.addWidget(self.settings_panel)
        setup_outer.addWidget(bottom_split, 2)

        self.tabs.addTab(setup_page, "⚙ Setup")

        # Tab 2: Processing
        processing_page = QWidget()
        processing_layout = QVBoxLayout(processing_page)
        self.processing_panel = ProcessingPanel()
        processing_layout.addWidget(self.processing_panel)
        action_row = QHBoxLayout()
        self.start_button = QPushButton("▶  Start Processing")
        self.start_button.setObjectName("startProcessingButton")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setEnabled(False)
        action_row.addWidget(self.start_button)
        action_row.addWidget(self.cancel_button)
        processing_layout.addLayout(action_row)
        self.tabs.addTab(processing_page, "⏳ Processing")

        # Tab 3: Results
        results_page = QWidget()
        results_layout = QVBoxLayout(results_page)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        results_layout.addWidget(self.log_view)
        result_buttons = QHBoxLayout()
        self.open_folder_button = QPushButton("📁  Open Folder")
        self.open_csv_button = QPushButton("📄  Open CSV")
        self.open_excel_button = QPushButton("📊  Open Excel")
        self.export_log_button = QPushButton("💾  Export Log")
        result_buttons.addWidget(self.open_folder_button)
        result_buttons.addWidget(self.open_csv_button)
        result_buttons.addWidget(self.open_excel_button)
        result_buttons.addWidget(self.export_log_button)
        results_layout.addLayout(result_buttons)
        self.tabs.addTab(results_page, "📋 Results")

        # Status bar
        self.status_ollama = QLabel("Ollama: checking...")
        self.status_model = QLabel("")
        self.status_context = QLabel("")
        self.statusBar().addPermanentWidget(self.status_ollama)
        self.statusBar().addPermanentWidget(self.status_model)
        self.statusBar().addPermanentWidget(self.status_context)

        self._connect_signals()
        self._apply_style()
        self.check_ollama()

    def _connect_signals(self) -> None:
        self.setup_panel.install_requested.connect(self.install_ollama)
        self.setup_panel.start_requested.connect(self.start_ollama)
        self.setup_panel.check_requested.connect(self.check_ollama)
        self.setup_panel.shutdown_requested.connect(self.shutdown_ollama)
        self.model_panel.model_changed.connect(lambda _: self.check_ollama())
        self.model_panel.check_models_requested.connect(self.check_installed_models)
        self.model_panel.pull_requested.connect(self.pull_model)
        self.model_panel.delete_requested.connect(self.delete_model)
        self.model_panel.test_requested.connect(self.test_model)
        self.file_panel.select_files_requested.connect(self.select_pdf_files)
        self.file_panel.select_folder_requested.connect(self.select_folder)
        self.file_panel.files_changed.connect(self.refresh_processing_table)
        self.settings_panel.select_excel_requested.connect(self.select_existing_excel)
        self.start_button.clicked.connect(self.start_processing)
        self.cancel_button.clicked.connect(self.cancel_processing)
        self.open_folder_button.clicked.connect(self.open_output_folder)
        self.open_csv_button.clicked.connect(lambda: self.open_output("csv"))
        self.open_excel_button.clicked.connect(lambda: self.open_output("xlsx"))
        self.export_log_button.clicked.connect(self.export_log)

    def _update_status_bar(self, status=None) -> None:
        if status is None:
            status = self.ollama.check_status(self.model_panel.selected_model())
        indicator = "🟢" if status.running else "🔴"
        self.status_ollama.setText(f"  {indicator} Ollama: {'running' if status.running else 'stopped'}  ")
        self.status_model.setText(f"  Model: {self.model_panel.selected_model()}  ")
        ctx_combo = self.settings_panel.context_length
        ctx_label = ctx_combo.currentText().split("(")[0].strip() if ctx_combo.currentIndex() >= 0 else ""
        self.status_context.setText(f"  Context: {ctx_label}  ")

    def _apply_style(self) -> None:
        self.setStyleSheet("""
            /* ── Base ── */
            QMainWindow, QWidget { background: #1e1e2e; color: #cdd6f4; font-size: 13px; }
            QLabel { color: #cdd6f4; }
            QLabel#appTitle { font-size: 22px; font-weight: 700; color: #cba6f7; }
            QLabel#appCredit { font-size: 13px; color: #a6adc8; margin-left: 8px; margin-top: 6px; }
            QLabel#appSubtitle { font-size: 13px; color: #a6adc8; margin-bottom: 4px; }

            /* ── Tabs ── */
            QTabWidget::pane { border: 1px solid #45475a; border-radius: 6px; background: #1e1e2e; }
            QTabBar::tab {
                background: #313244; color: #a6adc8; padding: 8px 14px;
                border: 1px solid #45475a; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected { background: #1e1e2e; color: #cba6f7; font-weight: 600; border-bottom: 2px solid #cba6f7; }
            QTabBar::tab:hover:!selected { background: #45475a; }

            /* ── Buttons ── */
            QPushButton {
                padding: 8px 14px; border-radius: 6px; font-weight: 600;
                background: #313244; border: 1px solid #45475a; color: #cdd6f4;
            }
            QPushButton:hover { background: #45475a; }
            QPushButton:pressed { background: #585b70; }
            QPushButton:disabled { background: #313244; color: #585b70; border-color: #313244; }

            QPushButton#selectPdfFilesButton, QPushButton#selectFolderButton {
                background: #1e3a5f; border: 1px solid #89b4fa; color: #89b4fa;
            }
            QPushButton#selectPdfFilesButton:hover, QPushButton#selectFolderButton:hover { background: #264a73; }

            QPushButton#startProcessingButton {
                background: #1a4731; border: 1px solid #a6e3a1; color: #a6e3a1; font-size: 14px;
            }
            QPushButton#startProcessingButton:hover { background: #245c3e; }
            QPushButton#startProcessingButton:disabled { background: #313244; color: #585b70; border-color: #313244; }

            QPushButton#cancelButton {
                background: #4a1f1f; border: 1px solid #f38ba8; color: #f38ba8;
            }
            QPushButton#cancelButton:hover { background: #5c2929; }

            QPushButton#checkAgainButton {
                background: #313244; border: 1px solid #6c7086; color: #bac2de;
            }
            QPushButton#checkAgainButton:hover { background: #45475a; }

            QPushButton#shutdownOllamaButton {
                background: #4a3420; border: 1px solid #fab387; color: #fab387;
            }
            QPushButton#shutdownOllamaButton:hover { background: #5c4029; }

            QPushButton#deleteModelButton {
                background: #4a1f1f; border: 1px solid #f38ba8; color: #f38ba8;
            }
            QPushButton#deleteModelButton:hover { background: #5c2929; }

            /* ── Inputs ── */
            QLineEdit, QComboBox, QTextEdit, QListWidget {
                background: #313244; border: 1px solid #45475a; border-radius: 5px;
                padding: 5px 8px; color: #cdd6f4; selection-background-color: #585b70;
            }
            QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
                border-color: #cba6f7;
            }
            QComboBox::drop-down { border: none; padding-right: 8px; }
            QComboBox QAbstractItemView {
                background: #313244; border: 1px solid #45475a; color: #cdd6f4;
                selection-background-color: #45475a;
            }

            /* ── Groups ── */
            QGroupBox {
                font-weight: 600; margin-top: 10px; border: 1px solid #45475a;
                border-radius: 6px; padding-top: 14px; color: #cba6f7;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 10px; padding: 0 6px; color: #cba6f7;
            }

            /* ── Table ── */
            QTableWidget {
                background: #1e1e2e; alternate-background-color: #262637;
                border: 1px solid #45475a; border-radius: 5px;
                gridline-color: #313244; color: #cdd6f4;
            }
            QTableWidget::item { padding: 4px; }
            QTableWidget::item:selected { background: #45475a; }
            QHeaderView::section {
                background: #313244; color: #cba6f7; font-weight: 600;
                border: none; border-bottom: 2px solid #45475a; padding: 6px;
            }

            /* ── Progress ── */
            QProgressBar {
                background: #313244; border: 1px solid #45475a; border-radius: 5px;
                text-align: center; color: #cdd6f4; min-height: 22px;
            }
            QProgressBar::chunk { background: #cba6f7; border-radius: 4px; }

            /* ── Splitter ── */
            QSplitter::handle { background: #45475a; width: 2px; height: 2px; }

            /* ── Scrollbar ── */
            QScrollBar:vertical {
                background: #1e1e2e; width: 10px; border: none; border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background: #45475a; min-height: 30px; border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover { background: #585b70; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar:horizontal {
                background: #1e1e2e; height: 10px; border: none; border-radius: 5px;
            }
            QScrollBar::handle:horizontal {
                background: #45475a; min-width: 30px; border-radius: 5px;
            }
            QScrollBar::handle:horizontal:hover { background: #585b70; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

            /* ── Checkbox ── */
            QCheckBox { color: #cdd6f4; spacing: 6px; }
            QCheckBox::indicator {
                width: 16px; height: 16px; border: 1px solid #45475a;
                border-radius: 3px; background: #313244;
            }
            QCheckBox::indicator:checked { background: #cba6f7; border-color: #cba6f7; }

            /* ── Status bar ── */
            QStatusBar { background: #181825; color: #a6adc8; border-top: 1px solid #313244; }
            QStatusBar QLabel { color: #a6adc8; font-size: 12px; padding: 2px 8px; }
        """)

    @Slot()
    def check_ollama(self) -> None:
        status = self.ollama.check_status(self.model_panel.selected_model())
        self.setup_panel.update_status(status)
        self.model_panel.set_installed_models(status.installed_models)
        self._update_status_bar(status)
        self.append_log(
            f"Ollama status: {'installed' if status.installed else 'not installed'}, "
            f"{'running' if status.running else 'not running'}, version {status.version}"
        )

    @Slot()
    def install_ollama(self) -> None:
        result = self.ollama.install_ollama()
        if result == "already_installed":
            self.append_log("Ollama is already installed.")
            self.check_ollama()
        elif result == "opened_terminal":
            self.append_log("Opened a terminal window to install Ollama.")
        else:
            self.append_log("Opened the Ollama download page.")

    @Slot()
    def start_ollama(self) -> None:
        if self.ollama.start_server():
            self.append_log("Ollama server is running.")
        else:
            QMessageBox.warning(self, "Ollama", "Could not start Ollama. Install Ollama first, then click Check again.")
        self.check_ollama()

    @Slot()
    def shutdown_ollama(self) -> None:
        unloaded, stopped = self.ollama.shutdown()
        if unloaded:
            self.append_log(f"Unloaded Ollama models: {', '.join(unloaded)}.")
        else:
            self.append_log("No loaded Ollama models were detected.")
        if stopped:
            self.append_log("Stopped Ollama processes.")
        else:
            self.append_log("No Ollama process was stopped.")
        time.sleep(0.5)
        self.check_ollama()
        if self.ollama.is_server_running():
            QMessageBox.warning(self, "Ollama", "Ollama still appears to be running.")

    @Slot()
    def check_installed_models(self) -> None:
        models = self.ollama.installed_models()
        self.model_panel.set_installed_models(models)
        self.append_log("Checked installed Ollama models.")

    @Slot(str)
    def pull_model(self, model_name: str) -> None:
        if self.ollama.pull_model(model_name):
            self.append_log(f"Opened a terminal window to download {model_name}.")
        else:
            QMessageBox.warning(self, "Model download", "Could not open a terminal window for model download.")

    @Slot(str)
    def delete_model(self, model_name: str) -> None:
        if not model_name:
            return
        confirm = QMessageBox.question(
            self,
            "Delete downloaded model",
            f"Delete the downloaded Ollama model {model_name} from disk?\n\n"
            "You can download it again later if needed.",
        )
        if confirm != QMessageBox.Yes:
            return

        ok, message = self.ollama.delete_model(model_name)
        self.append_log(message)
        if ok:
            self.check_ollama()
        else:
            QMessageBox.warning(self, "Delete downloaded model", message)

    @Slot(str)
    def test_model(self, model_name: str) -> None:
        ok, message = self.ollama.test_model(model_name)
        self.append_log(message)
        if ok:
            QMessageBox.information(self, "Model test", "Model is ready.")
        else:
            QMessageBox.warning(self, "Model test", message)

    @Slot()
    def select_pdf_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Select research paper PDFs", "", "PDF files (*.pdf)")
        if paths:
            self.file_panel.add_files(paths)
            if self.selected_folder is None:
                self.selected_folder = Path(paths[0]).parent
                self.file_panel.set_folder(self.selected_folder)

    @Slot()
    def select_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select output folder")
        if folder:
            self.selected_folder = Path(folder)
            self.file_panel.set_folder(self.selected_folder)

    @Slot()
    def select_existing_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select existing Excel file", "", "Excel files (*.xlsx)")
        if path:
            excel_path = Path(path)
            self.selected_folder = excel_path.parent
            self.file_panel.set_folder(self.selected_folder)
            self.settings_panel.output_name.setText(excel_path.stem)
            self.settings_panel.output_format.setCurrentText("XLSX")
            self.settings_panel.update_existing.setChecked(True)
            self.append_log(f"Selected existing Excel file: {excel_path}")

    @Slot()
    def refresh_processing_table(self) -> None:
        self.processing_panel.set_files(self.file_panel.files())

    @Slot()
    def start_processing(self) -> None:
        pdfs = [Path(path) for path in self.file_panel.files()]
        if not pdfs:
            QMessageBox.warning(self, "No PDFs", "Add at least one PDF before processing.")
            return
        if self.selected_folder is None:
            QMessageBox.warning(self, "No folder", "Select an output folder before processing.")
            return

        status = self.ollama.check_status(self.model_panel.selected_model())
        if not status.installed:
            QMessageBox.warning(self, "Ollama not installed", "Install Ollama before processing PDFs.")
            return
        if not status.running:
            QMessageBox.warning(self, "Ollama not running", "Start Ollama before processing PDFs.")
            return
        if self.model_panel.selected_model() not in status.installed_models:
            QMessageBox.warning(
                self,
                "Model not installed",
                "Download the selected model before processing PDFs.",
            )
            return

        values = self.settings_panel.values()
        settings = ProcessingSettings(
            folder=self.selected_folder,
            pdf_paths=pdfs,
            model_name=self.model_panel.selected_model(),
            output_format=values["output_format"],
            output_name=values["output_name"],
            update_existing=values["update_existing"],
            duplicate_behavior=values["duplicate_behavior"],
            summary_length=values["summary_length"],
            context_length=values["context_length"],
            output_columns=values["output_columns"],
        )
        self.append_log(f"Processing started with model {settings.model_name} and context {settings.context_length}.")
        logger.info("Selected files: %s", [str(path) for path in pdfs])
        self.processing_panel.set_files([str(path) for path in pdfs])
        self.start_button.setText("Processing...")
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)

        self.worker_thread = QThread()
        self.worker = PaperProcessingWorker(settings)
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.processing_panel.add_or_update)
        self.worker.batch_progress.connect(self.processing_panel.update_batch_progress)
        self.worker.log.connect(self.append_log)
        self.worker.user_error.connect(self.on_user_error)
        self.worker.failed.connect(self.on_file_failed)
        self.worker.finished.connect(self.on_processing_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker_thread.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.worker.duplicate_prompt.connect(self.on_duplicate_prompt)
        self.worker_thread.start()
        self.tabs.setCurrentIndex(1)

    @Slot()
    def cancel_processing(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.append_log("Cancel requested. The current file may finish before processing stops.")

    @Slot(str, str)
    def on_file_failed(self, path: str, message: str) -> None:
        self.append_log(f"Failed file: {Path(path).name}: {message}")

    @Slot(str, str)
    def on_user_error(self, title: str, message: str) -> None:
        self.append_log(f"{title}: {message}")
        QMessageBox.warning(self, title, message)

    @Slot(list)
    def on_processing_finished(self, output_paths: List[str]) -> None:
        self.output_paths = [Path(path) for path in output_paths]
        self.start_button.setText("▶  Start Processing")
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.append_log("Processing finished.")
        if self.output_paths:
            for path in self.output_paths:
                self.append_log(f"Output saved: {path}")
        self.tabs.setCurrentIndex(2)

    @Slot(object, object, object)
    def on_duplicate_prompt(self, row: Dict[str, str], duplicate: DuplicateMatch, worker: PaperProcessingWorker) -> None:
        message = (
            f"Duplicate detected by {duplicate.reason}.\n\n"
            f"New: {row.get('paper_title', '')}\n"
            f"Existing: {duplicate.existing_title}\n\n"
            "Replace the existing row?"
        )
        replace = QMessageBox.question(self, "Duplicate detected", message) == QMessageBox.Yes
        worker.set_duplicate_decision(replace)

    def append_log(self, message: str) -> None:
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
        self.log_view.append(line)
        logger.info(message)

    def open_output_folder(self) -> None:
        if self.selected_folder:
            open_path(self.selected_folder)

    def open_output(self, suffix: str) -> None:
        candidates = [path for path in self.output_paths if path.suffix.lower() == f".{suffix}"]
        if not candidates and self.selected_folder:
            output_name = self.settings_panel.values()["output_name"]
            candidate = self.selected_folder / f"{output_name}.{suffix}"
            if candidate.exists():
                candidates = [candidate]
        if not candidates:
            QMessageBox.information(self, "Open output", f"No .{suffix} output file is available yet.")
            return
        open_path(candidates[0])

    def export_log(self) -> None:
        if self.selected_folder is None:
            QMessageBox.warning(self, "Export log", "Select an output folder first.")
            return
        path = self.selected_folder / f"papermatrix_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path.write_text(self.log_view.toPlainText(), encoding="utf-8")
        self.append_log(f"Log exported: {path}")

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.worker:
            self.worker.cancel()
        if self.worker_thread and self.worker_thread.isRunning():
            self.append_log("Waiting briefly for processing worker to stop.")
            self.worker_thread.quit()
            self.worker_thread.wait(3000)
            if self.worker_thread.isRunning():
                logger.warning("Processing worker did not stop during close; terminating thread.")
                self.worker_thread.terminate()
                self.worker_thread.wait(3000)

        self.append_log("Closing PaperMatrix. Unloading Ollama models and stopping Ollama.")
        try:
            unloaded, stopped = self.ollama.shutdown()
            if unloaded:
                self.append_log(f"Unloaded Ollama models from memory: {', '.join(unloaded)}")
            if stopped:
                self.append_log("Stopped Ollama processes.")
            else:
                self.append_log("No Ollama process was running, or it was already stopped.")
        except Exception:
            logger.exception("Ollama shutdown during app close failed")
        event.accept()
