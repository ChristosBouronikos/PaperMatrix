# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QLabel, QGroupBox, QProgressBar, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget


class ProcessingPanel(QWidget):
    HEADERS = ["File name", "Status", "Current step", "Pages extracted", "Warnings", "Time elapsed"]

    def __init__(self) -> None:
        super().__init__()
        self._rows: Dict[str, int] = {}
        layout = QVBoxLayout(self)
        group = QGroupBox("Processing")
        group_layout = QVBoxLayout(group)
        self.status_label = QLabel("No processing started.")
        self.status_label.setWordWrap(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        group_layout.addWidget(self.status_label)
        group_layout.addWidget(self.progress_bar)
        group_layout.addWidget(self.table)
        layout.addWidget(group)

    def set_files(self, paths: Iterable[str]) -> None:
        paths = list(paths)
        self.table.setRowCount(0)
        self._rows.clear()
        self.update_batch_progress(0, len(paths), "Waiting to start.")
        for path in paths:
            self.add_or_update(path, status="Waiting", step="", pages="", warnings="", elapsed="")

    def update_batch_progress(self, completed: int, total: int, message: str) -> None:
        total = max(total, 0)
        completed = max(0, min(completed, total))
        self.status_label.setText(message or "Processing.")
        if total == 0:
            self.progress_bar.setValue(0)
            self.progress_bar.setFormat("0%")
            return
        percent = int((completed / total) * 100)
        self.progress_bar.setValue(percent)
        self.progress_bar.setFormat(f"{completed} of {total} files processed")

    def add_or_update(
        self,
        path: str,
        status: str,
        step: str,
        pages: str | int,
        warnings: str,
        elapsed: str,
    ) -> None:
        key = str(path)
        if key not in self._rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self._rows[key] = row
            self.table.setItem(row, 0, QTableWidgetItem(Path(path).name))
        row = self._rows[key]
        values = [Path(path).name, status, step, str(pages), warnings, elapsed]
        for column, value in enumerate(values):
            item = self.table.item(row, column)
            if item is None:
                item = QTableWidgetItem()
                self.table.setItem(row, column, item)
            item.setText(value)
            item.setBackground(self._status_color(status))
        self.table.resizeColumnsToContents()
        self.table.selectRow(row)

    @staticmethod
    def _status_color(status: str) -> QColor:
        if status == "Completed":
            return QColor("#dcfce7")
        if status == "Failed":
            return QColor("#fee2e2")
        if status == "Skipped duplicate":
            return QColor("#fef3c7")
        if status == "Waiting":
            return QColor("#f8fafc")
        return QColor("#dbeafe")
