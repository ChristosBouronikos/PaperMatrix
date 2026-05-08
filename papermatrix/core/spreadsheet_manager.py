# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import csv
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .schemas import COLUMN_WIDTHS, REQUIRED_COLUMNS, ensure_required_columns
from .utils import timestamp_for_filename

logger = logging.getLogger(__name__)


@dataclass
class OutputTargets:
    csv_path: Optional[Path] = None
    xlsx_path: Optional[Path] = None


class SpreadsheetManager:
    def __init__(self, folder: Path, base_name: str = "research_papers_matrix"):
        self.folder = Path(folder)
        self.base_name = base_name.strip() or "research_papers_matrix"

    @property
    def csv_path(self) -> Path:
        return self.folder / f"{self.base_name}.csv"

    @property
    def xlsx_path(self) -> Path:
        return self.folder / f"{self.base_name}.xlsx"

    def targets_for(self, output_format: str, prefer_existing_xlsx: bool = True) -> OutputTargets:
        output_format = output_format.lower()
        if prefer_existing_xlsx and self.xlsx_path.exists() and output_format == "csv":
            return OutputTargets(xlsx_path=self.xlsx_path)
        if output_format == "csv":
            return OutputTargets(csv_path=self.csv_path)
        if output_format == "xlsx":
            return OutputTargets(xlsx_path=self.xlsx_path)
        return OutputTargets(csv_path=self.csv_path, xlsx_path=self.xlsx_path)

    def load_existing_rows(self, targets: OutputTargets) -> List[Dict[str, str]]:
        if targets.xlsx_path and targets.xlsx_path.exists():
            return self._read_xlsx(targets.xlsx_path)
        if targets.csv_path and targets.csv_path.exists():
            return self._read_csv(targets.csv_path)
        if self.xlsx_path.exists():
            return self._read_xlsx(self.xlsx_path)
        if self.csv_path.exists():
            return self._read_csv(self.csv_path)
        return []

    def write_rows(
        self,
        rows: Iterable[Dict[str, str]],
        targets: OutputTargets,
        selected_columns: Optional[List[str]] = None,
        create_backup: bool = True,
    ) -> List[Path]:
        rows = [ensure_required_columns(row) for row in rows]
        written: List[Path] = []
        if targets.csv_path:
            headers = self._headers_for_path(targets.csv_path, rows, selected_columns)
            if create_backup:
                self._backup_if_exists(targets.csv_path)
            self._write_csv(rows, targets.csv_path, headers)
            written.append(targets.csv_path)
        if targets.xlsx_path:
            headers = self._headers_for_path(targets.xlsx_path, rows, selected_columns)
            if create_backup:
                self._backup_if_exists(targets.xlsx_path)
            self._write_xlsx(rows, targets.xlsx_path, headers)
            written.append(targets.xlsx_path)
        return written

    def _backup_if_exists(self, path: Path) -> None:
        if not path.exists():
            return
        backup = path.with_name(f"{path.stem}.backup_{timestamp_for_filename()}{path.suffix}")
        shutil.copy2(path, backup)
        logger.info("Created backup %s", backup)

    def _read_csv(self, path: Path) -> List[Dict[str, str]]:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            return [ensure_required_columns({k: (v or "") for k, v in row.items()}) for row in reader]

    def _headers_for_path(
        self,
        path: Path,
        rows: List[Dict[str, str]],
        selected_columns: Optional[List[str]],
    ) -> List[str]:
        existing_headers = self._read_headers(path) if path.exists() else []
        if selected_columns is None:
            extra_columns = []
            for row in rows:
                for column in row:
                    if column not in REQUIRED_COLUMNS and column != "file_hash" and column not in extra_columns:
                        extra_columns.append(column)
            selected = REQUIRED_COLUMNS + extra_columns + ["file_hash"]
        else:
            selected = selected_columns
        headers = [header for header in existing_headers if header]
        for column in selected:
            if column and column not in headers:
                headers.append(column)
        if not headers:
            headers = list(selected)
        return headers

    def _read_headers(self, path: Path) -> List[str]:
        if path.suffix.lower() == ".xlsx":
            workbook = load_workbook(path, read_only=True)
            worksheet = workbook.active
            return [str(cell.value or "").strip() for cell in worksheet[1]]
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            return [header.strip() for header in next(reader, [])]

    def _write_csv(self, rows: List[Dict[str, str]], path: Path, fieldnames: List[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_name(f".{path.stem}.tmp{path.suffix}")
        with temp_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, quoting=csv.QUOTE_ALL, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({field: row.get(field, "") for field in fieldnames})
        temp_path.replace(path)
        logger.info("Wrote CSV %s", path)

    def _read_xlsx(self, path: Path) -> List[Dict[str, str]]:
        workbook = load_workbook(path)
        worksheet = workbook.active
        headers = [str(cell.value or "").strip() for cell in worksheet[1]]
        rows: List[Dict[str, str]] = []
        for values in worksheet.iter_rows(min_row=2, values_only=True):
            row = {}
            for index, header in enumerate(headers):
                if not header:
                    continue
                value = values[index] if index < len(values) else ""
                row[header] = "" if value is None else str(value)
            rows.append(ensure_required_columns(row))
        return rows

    def _write_xlsx(self, rows: List[Dict[str, str]], path: Path, headers: List[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Research Papers"
        worksheet.append(headers)
        for row in rows:
            worksheet.append([row.get(header, "") for header in headers])

        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for cell in worksheet[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        worksheet.row_dimensions[1].height = 30

        summary_index = headers.index("detailed_paper_summary") + 1 if "detailed_paper_summary" in headers else None
        references_index = headers.index("important_references") + 1 if "important_references" in headers else None
        for row_index in range(2, worksheet.max_row + 1):
            summary = str(worksheet.cell(row=row_index, column=summary_index).value or "") if summary_index else ""
            references = str(worksheet.cell(row=row_index, column=references_index).value or "") if references_index else ""
            height = 120
            if len(summary) > 1200 or len(references) > 1000:
                height = 180
            if len(summary) > 2500:
                height = 220
            worksheet.row_dimensions[row_index].height = height
            for cell in worksheet[row_index]:
                cell.alignment = Alignment(wrap_text=True, vertical="top")

        for index, header in enumerate(headers, start=1):
            width = COLUMN_WIDTHS.get(header, 25)
            worksheet.column_dimensions[get_column_letter(index)].width = width

        temp_path = path.with_name(f".{path.stem}.tmp{path.suffix}")
        workbook.save(temp_path)
        temp_path.replace(path)
        logger.info("Wrote XLSX %s", path)
