# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from pathlib import Path

import pandas as pd
import pytest

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("pandas")

from papermatrix.core.spreadsheet_manager import OutputTargets, SpreadsheetManager


def sample_row(title="A Paper"):
    return {
        "authors_apa_short": "Smith",
        "paper_title": title,
        "abstract": "Abstract text.",
        "year": "2024",
        "doi": "10.123/test",
        "journal_or_source": "Journal",
        "methodology": "Qualitative interview study",
        "participants": "N = 12 adults",
        "tools_or_instruments": "Interview protocol",
        "data_analysis_methods": "Thematic analysis",
        "main_findings": "Findings reported.",
        "detailed_paper_summary": "Long summary.",
        "important_references": "Smith, J. (2020). Prior work.",
        "keywords": "research, methods",
        "pdf_filename": "paper.pdf",
        "pdf_path": "/tmp/paper.pdf",
        "date_added": "2026-05-08T12:00:00",
        "extraction_status": "completed",
        "notes_or_warnings": "",
        "file_hash": "abc",
    }


def test_csv_create_and_update_preserves_rows(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(csv_path=manager.csv_path)
    manager.write_rows([sample_row("First")], targets)
    rows = manager.load_existing_rows(targets)
    rows.append(sample_row("Second"))
    manager.write_rows(rows, targets)
    loaded = manager.load_existing_rows(targets)
    assert [row["paper_title"] for row in loaded] == ["First", "Second"]
    assert list(tmp_path.glob("research_papers_matrix.backup_*.csv"))


def test_csv_can_write_multiple_times_with_single_batch_backup(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(csv_path=manager.csv_path)
    manager.write_rows([sample_row("Existing")], targets)
    rows = manager.load_existing_rows(targets)
    rows.append(sample_row("First new"))
    manager.write_rows(rows, targets, create_backup=True)
    rows.append(sample_row("Second new"))
    manager.write_rows(rows, targets, create_backup=False)

    loaded = manager.load_existing_rows(targets)
    assert [row["paper_title"] for row in loaded] == ["Existing", "First new", "Second new"]
    assert len(list(tmp_path.glob("research_papers_matrix.backup_*.csv"))) == 1


def test_xlsx_create_and_format(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(xlsx_path=manager.xlsx_path)
    manager.write_rows([sample_row()], targets)
    workbook = openpyxl.load_workbook(manager.xlsx_path)
    worksheet = workbook.active
    assert worksheet.freeze_panes == "A2"
    assert worksheet.auto_filter.ref is not None
    assert worksheet["A1"].font.bold
    assert worksheet["A2"].alignment.wrap_text
    assert worksheet.row_dimensions[2].height >= 120


def test_missing_columns_are_added(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(csv_path=manager.csv_path)
    manager.write_rows([{"paper_title": "Partial", "custom_note": "keep me"}], targets)
    loaded = manager.load_existing_rows(targets)
    assert loaded[0]["authors_apa_short"] == ""
    assert loaded[0]["custom_note"] == "keep me"


def test_selected_columns_are_appended_after_existing_headers(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(csv_path=manager.csv_path)
    manager.csv_path.write_text("legacy_id,paper_title\n1,Existing\n", encoding="utf-8")
    rows = manager.load_existing_rows(targets)
    rows.append(sample_row("Second"))

    manager.write_rows(rows, targets, ["authors_apa_short", "doi"])

    data_frame = pd.read_csv(manager.csv_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    assert list(data_frame.columns) == ["legacy_id", "paper_title", "authors_apa_short", "doi"]
    assert data_frame.iloc[1]["authors_apa_short"] == "Smith"
    assert data_frame.iloc[1]["doi"] == "10.123/test"


def test_unselected_existing_columns_are_empty_for_new_rows(tmp_path: Path):
    manager = SpreadsheetManager(tmp_path)
    targets = OutputTargets(csv_path=manager.csv_path)
    manager.csv_path.write_text("paper_title,methodology,doi\nExisting,Old method,old-doi\n", encoding="utf-8")
    rows = manager.load_existing_rows(targets)
    new_row = {
        "paper_title": "New",
        "methodology": "Should not be filled",
        "doi": "10.123/new",
    }
    rows.append({"doi": new_row["doi"]})

    manager.write_rows(rows, targets, ["doi"])

    data_frame = pd.read_csv(manager.csv_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    assert data_frame.iloc[0]["methodology"] == "Old method"
    assert data_frame.iloc[1]["paper_title"] == ""
    assert data_frame.iloc[1]["methodology"] == ""
    assert data_frame.iloc[1]["doi"] == "10.123/new"
