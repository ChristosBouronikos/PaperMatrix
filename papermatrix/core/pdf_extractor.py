# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .reference_extractor import extract_references
from .utils import compute_sha256, join_warnings, truncate_text

logger = logging.getLogger(__name__)

SECTION_HEADINGS = [
    "Abstract",
    "Introduction",
    "Background",
    "Literature Review",
    "Methods",
    "Methodology",
    "Materials and Methods",
    "Participants",
    "Sample",
    "Procedure",
    "Instruments",
    "Measures",
    "Data Analysis",
    "Results",
    "Findings",
    "Discussion",
    "Conclusion",
    "Limitations",
    "References",
    "Bibliography",
]

CANONICAL_SECTION_HEADINGS = {heading.lower(): heading for heading in SECTION_HEADINGS}


@dataclass
class PageText:
    page_number: int
    text: str


@dataclass
class ExtractedPaperText:
    pdf_path: Path
    file_hash: str
    pages: List[PageText]
    full_text: str
    page_count: int
    poor_text: bool
    warnings: List[str] = field(default_factory=list)
    first_pages_text: str = ""
    abstract_text: str = ""
    methods_text: str = ""
    results_text: str = ""
    discussion_text: str = ""
    sections: Dict[str, str] = field(default_factory=dict)
    references_text: str = ""
    full_text_excerpted_or_chunked: str = ""


def is_poor_text(full_text: str, page_count: int) -> bool:
    replacement_count = full_text.count("\ufffd")
    avg_per_page = len(full_text.strip()) / max(page_count, 1)
    return len(full_text.strip()) < 1500 or avg_per_page < 20 or replacement_count > max(10, len(full_text) * 0.01)


def detect_sections(full_text: str) -> Dict[str, str]:
    heading_pattern = "|".join(re.escape(heading) for heading in sorted(SECTION_HEADINGS, key=len, reverse=True))
    pattern = re.compile(rf"(?im)^\s*(?:\d+\.?\s*)?({heading_pattern})\s*$")
    matches = list(pattern.finditer(full_text or ""))
    sections: Dict[str, str] = {}
    for index, match in enumerate(matches):
        raw_name = match.group(1).strip()
        name = CANONICAL_SECTION_HEADINGS.get(raw_name.lower(), raw_name)
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(full_text)
        body = full_text[start:end].strip()
        if body:
            sections[name] = body
    return sections


def extract_abstract(full_text: str, sections: Dict[str, str]) -> str:
    if "Abstract" in sections:
        return truncate_text(sections["Abstract"], 5000)
    match = re.search(r"(?is)\babstract\b\s*(.*?)(?:\n\s*(?:keywords|introduction|background)\b)", full_text or "")
    if match:
        return truncate_text(match.group(1).strip(), 5000)
    return ""


def extract_section_group(sections: Dict[str, str], names: List[str], max_chars: int = 12000) -> str:
    parts = []
    for name in names:
        text = sections.get(name, "")
        if text:
            parts.append(f"{name}\n{text}")
    return truncate_text("\n\n".join(parts), max_chars)


class PDFExtractor:
    def extract(
        self,
        pdf_path: Path,
        visual_fallback: bool = False,
        vision_text_callback: Optional[Callable[[int, bytes], str]] = None,
    ) -> ExtractedPaperText:
        pdf_path = Path(pdf_path)
        file_hash = compute_sha256(pdf_path)
        warnings: List[str] = []
        try:
            import fitz
        except Exception as exc:  # pragma: no cover - dependency is installed by requirements.
            raise RuntimeError("PyMuPDF is not installed. Install requirements.txt first.") from exc

        pages: List[PageText] = []
        try:
            with fitz.open(pdf_path) as document:
                for page_index, page in enumerate(document, start=1):
                    text = page.get_text("text") or ""
                    pages.append(PageText(page_number=page_index, text=text))

                full_text = "\n\n".join(page.text for page in pages)
                poor_text = is_poor_text(full_text, len(pages))
                if poor_text:
                    warnings.append("Scanned or image-heavy PDF detected.")
                    if visual_fallback and vision_text_callback:
                        logger.info("Attempting visual fallback for %s", pdf_path)
                        visual_pages: List[PageText] = []
                        for page_index, page in enumerate(document, start=1):
                            if page_index > 8:
                                warnings.append("Visual fallback limited to first 8 pages.")
                                break
                            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                            page_text = vision_text_callback(page_index, pixmap.tobytes("png"))
                            visual_pages.append(PageText(page_index, page_text))
                        if visual_pages:
                            pages = visual_pages
                            full_text = "\n\n".join(page.text for page in pages)
                            poor_text = is_poor_text(full_text, len(pages))
                            warnings.append("Text extracted with visual fallback.")
        except Exception:
            logger.exception("Failed to extract PDF text from %s", pdf_path)
            raise

        sections = detect_sections(full_text)
        reference_result = extract_references(full_text)
        if reference_result.warning:
            warnings.append(reference_result.warning)

        first_pages_text = "\n\n".join(page.text for page in pages[:2])
        abstract_text = extract_abstract(full_text, sections)
        methods_text = extract_section_group(
            sections,
            [
                "Methods",
                "Methodology",
                "Materials and Methods",
                "Participants",
                "Sample",
                "Procedure",
                "Instruments",
                "Measures",
                "Data Analysis",
            ],
        )
        results_text = extract_section_group(sections, ["Results", "Findings"], 12000)
        discussion_text = extract_section_group(sections, ["Discussion", "Conclusion", "Limitations"], 12000)
        return ExtractedPaperText(
            pdf_path=pdf_path,
            file_hash=file_hash,
            pages=pages,
            full_text=full_text,
            page_count=len(pages),
            poor_text=poor_text,
            warnings=warnings,
            first_pages_text=truncate_text(first_pages_text, 12000),
            abstract_text=abstract_text,
            methods_text=methods_text,
            results_text=results_text,
            discussion_text=discussion_text,
            sections=sections,
            references_text=reference_result.references_text,
            full_text_excerpted_or_chunked=truncate_text(full_text, 60000),
        )

    @staticmethod
    def warning_text(extracted: ExtractedPaperText) -> str:
        return join_warnings(extracted.warnings)
