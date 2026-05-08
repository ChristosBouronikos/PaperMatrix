# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from papermatrix.core.schemas import DEFAULT_OUTPUT_BASENAME


EXPORT_COLUMN_OPTIONS = [
    ("authors_apa_short", "Authors"),
    ("paper_title", "Title"),
    ("abstract", "Abstract"),
    ("detailed_paper_summary", "Summary"),
    ("methodology", "Methodology"),
    ("participants", "Number of participants / sample"),
    ("doi", "DOI"),
    ("important_references", "Important references"),
    ("year", "Year"),
    ("journal_or_source", "Journal or source"),
    ("main_findings", "Main findings"),
    ("tools_or_instruments", "Tools or instruments"),
    ("data_analysis_methods", "Data analysis methods"),
    ("keywords", "Keywords"),
    ("pdf_filename", "PDF filename"),
    ("pdf_path", "PDF path"),
    ("date_added", "Date added"),
    ("extraction_status", "Extraction status"),
    ("notes_or_warnings", "Notes or warnings"),
    ("file_hash", "File hash"),
]

CONTEXT_LENGTH_OPTIONS = [
    ("Standard (8k, lower memory)", 8192),
    ("Boosted (16k, recommended)", 16384),
    ("Large (32k, more RAM)", 32768),
    ("Very large (64k, high RAM)", 65536),
]


class PdfDropList(QListWidget):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setMinimumHeight(180)
        self.setAlternatingRowColors(True)

    def dragEnterEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:  # type: ignore[override]
        paths = []
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.suffix.lower() == ".pdf":
                paths.append(str(path))
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class FileInputPanel(QWidget):
    select_files_requested = Signal()
    select_folder_requested = Signal()
    files_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        group = QGroupBox("File input")
        group_layout = QVBoxLayout(group)

        self.folder_label = QLabel("No folder selected")
        self.folder_label.setWordWrap(True)
        self.drop_label = QLabel("Drop research paper PDFs here")
        self.drop_label.setAlignment(Qt.AlignCenter)
        self.drop_label.setStyleSheet(
            "QLabel { border: 2px dashed #7c8aa0; padding: 18px; background: #f8fafc; }"
        )
        self.file_list = PdfDropList()

        button_row = QHBoxLayout()
        self.select_files_button = QPushButton("1) Select PDF files")
        self.select_files_button.setObjectName("selectPdfFilesButton")
        self.select_folder_button = QPushButton("2) Select folder")
        self.select_folder_button.setObjectName("selectFolderButton")
        self.remove_button = QPushButton("Remove selected PDF")
        self.clear_button = QPushButton("Clear list")
        button_row.addWidget(self.select_files_button)
        button_row.addWidget(self.select_folder_button)
        button_row.addWidget(self.remove_button)
        button_row.addWidget(self.clear_button)

        group_layout.addWidget(self.folder_label)
        group_layout.addWidget(self.drop_label)
        group_layout.addWidget(self.file_list)
        group_layout.addLayout(button_row)
        layout.addWidget(group)

        self.select_files_button.clicked.connect(self.select_files_requested.emit)
        self.select_folder_button.clicked.connect(self.select_folder_requested.emit)
        self.remove_button.clicked.connect(self.remove_selected)
        self.clear_button.clicked.connect(self.clear_files)
        self.file_list.files_dropped.connect(self.add_files)

    def set_folder(self, folder: Path) -> None:
        self.folder_label.setText(str(folder))

    def add_files(self, paths: Iterable[str]) -> None:
        existing = set(self.files())
        for path_text in paths:
            path = Path(path_text)
            if path.suffix.lower() != ".pdf":
                continue
            absolute = str(path.resolve())
            if absolute in existing:
                continue
            item = QListWidgetItem(path.name)
            item.setData(Qt.UserRole, absolute)
            item.setToolTip(absolute)
            self.file_list.addItem(item)
            existing.add(absolute)
        self.files_changed.emit()

    def remove_selected(self) -> None:
        for item in self.file_list.selectedItems():
            self.file_list.takeItem(self.file_list.row(item))
        self.files_changed.emit()

    def clear_files(self) -> None:
        self.file_list.clear()
        self.files_changed.emit()

    def files(self) -> List[str]:
        return [
            str(self.file_list.item(index).data(Qt.UserRole))
            for index in range(self.file_list.count())
        ]


class SettingsPanel(QWidget):
    select_excel_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        group = QGroupBox("Settings")
        form = QFormLayout(group)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        self.output_format = QComboBox()
        self.output_format.addItems(["CSV", "XLSX", "Both"])
        self.output_format.setCurrentText("CSV")
        self.output_name = QLineEdit(DEFAULT_OUTPUT_BASENAME)
        self.update_existing = QCheckBox("Update existing file when present")
        self.update_existing.setChecked(True)
        self.select_excel_button = QPushButton("Select existing Excel file")

        self.duplicate_behavior = QComboBox()
        self.duplicate_behavior.addItems(
            [
                "Skip duplicates",
                "Ask before replacing duplicate",
                "Update existing row if duplicate found",
            ]
        )
        self.duplicate_help = QLabel(
            "Duplicates are detected by same DOI, file hash, or title similarity above 95 percent."
        )
        self.duplicate_help.setWordWrap(True)

        self.extraction_mode = QComboBox()
        self.extraction_mode.addItems(["Fast text extraction", "Text extraction with visual fallback"])

        self.summary_length = QComboBox()
        self.summary_length.addItems(["Concise", "Standard", "Detailed"])
        self.summary_length.setCurrentText("Detailed")

        self.context_length = QComboBox()
        for label, value in CONTEXT_LENGTH_OPTIONS:
            self.context_length.addItem(label, value)
        self.context_length.setCurrentIndex(1)
        self.context_help = QLabel(
            "Higher context lets the model see more text at once, but uses more RAM and can be slower."
        )
        self.context_help.setWordWrap(True)

        columns_group = QGroupBox("CSV / Excel columns to fill")
        columns_layout = QGridLayout(columns_group)
        self.column_checks: dict[str, QCheckBox] = {}
        for index, (column, label) in enumerate(EXPORT_COLUMN_OPTIONS):
            checkbox = QCheckBox(label)
            checkbox.setChecked(True)
            checkbox.setToolTip(column)
            self.column_checks[column] = checkbox
            columns_layout.addWidget(checkbox, index // 2, index % 2)

        for combo in (
            self.output_format,
            self.duplicate_behavior,
            self.extraction_mode,
            self.summary_length,
            self.context_length,
        ):
            combo.setMinimumWidth(300)
            combo.setMinimumContentsLength(32)
            combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)

        form.addRow("Output format", self.output_format)
        form.addRow("Output filename", self.output_name)
        form.addRow("", self.update_existing)
        form.addRow("", self.select_excel_button)
        form.addRow("Duplicate behavior", self.duplicate_behavior)
        form.addRow("", self.duplicate_help)
        form.addRow("Text extraction mode", self.extraction_mode)
        form.addRow("Summary length", self.summary_length)
        form.addRow("Model context", self.context_length)
        form.addRow("", self.context_help)
        layout.addWidget(group)
        layout.addWidget(columns_group)
        layout.addStretch()
        self.select_excel_button.clicked.connect(self.select_excel_requested.emit)

    def values(self) -> dict:
        output_name = self.output_name.text().strip() or DEFAULT_OUTPUT_BASENAME
        lowered = output_name.lower()
        if lowered.endswith(".csv") or lowered.endswith(".xlsx"):
            output_name = str(Path(output_name).with_suffix(""))
        return {
            "output_format": self.output_format.currentText(),
            "output_name": output_name,
            "update_existing": self.update_existing.isChecked(),
            "duplicate_behavior": self.duplicate_behavior.currentText(),
            "extraction_mode": self.extraction_mode.currentText(),
            "summary_length": self.summary_length.currentText(),
            "context_length": int(self.context_length.currentData()),
            "output_columns": self.selected_output_columns(),
        }

    def selected_output_columns(self) -> List[str]:
        selected = [
            column
            for column, _ in EXPORT_COLUMN_OPTIONS
            if self.column_checks[column].isChecked()
        ]
        return selected or ["paper_title"]
