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

from PySide6.QtCore import QObject, QThread, Signal, Slot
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
    extraction_mode: str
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
                visual_enabled = (
                    self.settings.extraction_mode == "Text extraction with visual fallback"
                    and OllamaManager.is_vision_model(self.settings.model_name)
                )
                extracted = extractor.extract(
                    pdf_path,
                    visual_fallback=visual_enabled,
                    vision_text_callback=analyzer.image_page_to_text if visual_enabled else None,
                )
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
                logger.exception("Processing failed for %s", pdf_path)
                self.failed.emit(str(pdf_path), str(exc))
                self.log.emit(f"Failed: {pdf_path.name}: {exc}")
                failed_row = self._failed_row(pdf_path, exc)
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
                self._emit_progress(pdf_path, "Failed", str(exc), 0, str(exc), started)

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

    def _failed_row(self, pdf_path: Path, exc: Exception) -> PaperRow:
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
            notes_or_warnings=str(exc),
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
        self.setWindowTitle("PaperMatrix: Research Paper CSV Builder")
        self.resize(1180, 780)
        self.ollama = OllamaManager()
        self.selected_folder: Optional[Path] = None
        self.output_paths: List[Path] = []
        self.worker: Optional[PaperProcessingWorker] = None
        self.worker_thread: Optional[QThread] = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        title = QLabel("PaperMatrix")
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("Local Research Paper Summarizer and Literature Matrix Builder")
        subtitle.setStyleSheet("color: #475569;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.setup_panel = SetupPanel()
        self.model_panel = ModelPanel()
        setup_split = QSplitter()
        setup_split.addWidget(self.setup_panel)
        setup_split.addWidget(self.model_panel)
        self.tabs.addTab(setup_split, "1) Setup model")

        files_page = QWidget()
        files_layout = QHBoxLayout(files_page)
        self.file_panel = FileInputPanel()
        self.settings_panel = SettingsPanel()
        files_layout.addWidget(self.file_panel, 3)
        files_layout.addWidget(self.settings_panel, 2)
        self.tabs.addTab(files_page, "2) File settings")

        processing_page = QWidget()
        processing_layout = QVBoxLayout(processing_page)
        self.processing_panel = ProcessingPanel()
        processing_layout.addWidget(self.processing_panel)
        action_row = QHBoxLayout()
        self.start_button = QPushButton("Start processing")
        self.start_button.setObjectName("startProcessingButton")
        self.cancel_button = QPushButton("Cancel processing")
        self.cancel_button.setEnabled(False)
        action_row.addWidget(self.start_button)
        action_row.addWidget(self.cancel_button)
        processing_layout.addLayout(action_row)
        self.tabs.addTab(processing_page, "3) Processing")

        results_page = QWidget()
        results_layout = QVBoxLayout(results_page)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        results_layout.addWidget(self.log_view)
        result_buttons = QHBoxLayout()
        self.open_folder_button = QPushButton("Open output folder")
        self.open_csv_button = QPushButton("Open CSV")
        self.open_excel_button = QPushButton("Open Excel")
        self.export_log_button = QPushButton("Export log")
        result_buttons.addWidget(self.open_folder_button)
        result_buttons.addWidget(self.open_csv_button)
        result_buttons.addWidget(self.open_excel_button)
        result_buttons.addWidget(self.export_log_button)
        results_layout.addLayout(result_buttons)
        self.tabs.addTab(results_page, "4) Results log")

        self._connect_signals()
        self._apply_style()
        self.check_ollama()

    def _connect_signals(self) -> None:
        self.setup_panel.install_requested.connect(self.install_ollama)
        self.setup_panel.start_requested.connect(self.start_ollama)
        self.setup_panel.check_requested.connect(self.check_ollama)
        self.model_panel.model_changed.connect(lambda _: self.check_ollama())
        self.model_panel.check_models_requested.connect(self.check_installed_models)
        self.model_panel.pull_requested.connect(self.pull_model)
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

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget { font-size: 13px; }
            QPushButton { padding: 7px 10px; }
            QPushButton#selectPdfFilesButton, QPushButton#selectFolderButton {
                background: #eff6ff;
                border: 1px solid #93c5fd;
                border-radius: 4px;
                color: #1e3a8a;
                font-weight: 600;
            }
            QPushButton#selectPdfFilesButton:hover, QPushButton#selectFolderButton:hover {
                background: #dbeafe;
            }
            QPushButton#startProcessingButton {
                background: #ecfdf5;
                border: 1px solid #86efac;
                border-radius: 4px;
                color: #166534;
                font-weight: 700;
            }
            QPushButton#startProcessingButton:hover { background: #dcfce7; }
            QPushButton#checkAgainButton {
                background: #f8fafc;
                border: 1px solid #64748b;
                border-radius: 4px;
                color: #334155;
                font-weight: 600;
            }
            QPushButton#checkAgainButton:hover { background: #e2e8f0; }
            QGroupBox { font-weight: 600; margin-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
            QLineEdit, QComboBox, QTextEdit, QListWidget, QTableWidget {
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
            }
            """
        )

    @Slot()
    def check_ollama(self) -> None:
        status = self.ollama.check_status(self.model_panel.selected_model())
        self.setup_panel.update_status(status)
        self.model_panel.set_installed_models(status.installed_models)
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
            extraction_mode=values["extraction_mode"],
            summary_length=values["summary_length"],
            context_length=values["context_length"],
            output_columns=values["output_columns"],
        )
        self.append_log(f"Processing started with model {settings.model_name} and context {settings.context_length}.")
        logger.info("Selected files: %s", [str(path) for path in pdfs])
        self.processing_panel.set_files([str(path) for path in pdfs])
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
        self.tabs.setCurrentIndex(2)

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
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.append_log("Processing finished.")
        if self.output_paths:
            for path in self.output_paths:
                self.append_log(f"Output saved: {path}")
        self.tabs.setCurrentIndex(3)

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
