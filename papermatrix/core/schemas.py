# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field, field_validator

class SafeBaseModel(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def coerce_to_str(cls, v: Any) -> Any:
        if isinstance(v, list):
            return ", ".join(str(i).strip() for i in v if i)
        elif isinstance(v, dict):
            return str(v)
        return v


ExtractionStatus = Literal[
    "completed",
    "completed_with_warnings",
    "skipped_duplicate",
    "failed",
]


REQUIRED_COLUMNS: List[str] = [
    "year",
    "authors_apa_short",
    "paper_title",
    "abstract",
    "detailed_paper_summary",
    "doi",
    "journal_or_source",
    "methodology",
    "participants",
    "tools_or_instruments",
    "data_analysis_methods",
    "main_findings",
    "important_references",
    "keywords",
    "date_added",
]

INTERNAL_COLUMNS: List[str] = ["file_hash"]

ALL_COLUMNS: List[str] = REQUIRED_COLUMNS + INTERNAL_COLUMNS

MODEL_OPTIONS: List[str] = [
    "gemma4:e2b",
]

DEFAULT_OUTPUT_BASENAME = "research_papers_matrix"

COLUMN_WIDTHS: Dict[str, int] = {
    "authors_apa_short": 25,
    "paper_title": 55,
    "abstract": 80,
    "year": 12,
    "doi": 25,
    "journal_or_source": 35,
    "methodology": 50,
    "participants": 35,
    "tools_or_instruments": 45,
    "data_analysis_methods": 45,
    "main_findings": 60,
    "detailed_paper_summary": 90,
    "important_references": 90,
    "keywords": 40,
    "pdf_filename": 35,
    "pdf_path": 60,
    "date_added": 22,
    "extraction_status": 24,
    "notes_or_warnings": 50,
    "file_hash": 20,
}


class MetadataExtraction(SafeBaseModel):
    authors_apa_short: str = "Unknown author"
    paper_title: str = "Not detected"
    year: str = "Not detected"
    doi: str = ""
    journal_or_source: str = "Not detected"
    keywords: str = ""
    notes_or_warnings: str = ""


class SectionSummary(SafeBaseModel):
    section_name: str = ""
    research_problem: str = "Not reported in this section"
    aim: str = "Not reported in this section"
    methodology: str = "Not reported in this section"
    participants: str = "Not reported in this section"
    tools_or_instruments: str = "Not reported in this section"
    data_analysis_methods: str = "Not reported in this section"
    findings: str = "Not reported in this section"
    limitations: str = "Not reported in this section"
    important_citations_mentioned: str = ""
    warnings: str = ""


class FinalSynthesis(SafeBaseModel):
    authors_apa_short: str = "Unknown author"
    paper_title: str = "Not detected"
    year: str = "Not detected"
    doi: str = ""
    journal_or_source: str = "Not detected"
    methodology: str = "Not reported in the extracted text"
    participants: str = "Not reported in the extracted text"
    tools_or_instruments: str = "Not reported in the extracted text"
    data_analysis_methods: str = "Not reported in the extracted text"
    main_findings: str = "Not reported in the extracted text"
    detailed_paper_summary: str = "Not reported in the extracted text"
    important_references: str = "References section not reliably detected."
    keywords: str = ""
    notes_or_warnings: str = ""


class PaperRow(FinalSynthesis):
    abstract: str = ""
    pdf_filename: str = ""
    pdf_path: str = ""
    date_added: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    extraction_status: ExtractionStatus = "completed"
    file_hash: str = ""

    def visible_dict(self) -> Dict[str, Any]:
        data = self.model_dump()
        return {column: data.get(column, "") for column in REQUIRED_COLUMNS}

    def full_dict(self) -> Dict[str, Any]:
        data = self.model_dump()
        return {column: data.get(column, "") for column in ALL_COLUMNS}


def ensure_required_columns(row: Dict[str, Any]) -> Dict[str, str]:
    cleaned: Dict[str, str] = {}
    for column in ALL_COLUMNS:
        value = row.get(column, "")
        if value is None:
            value = ""
        cleaned[column] = str(value)
    for column, value in row.items():
        if column in cleaned:
            continue
        cleaned[column] = "" if value is None else str(value)
    return cleaned
