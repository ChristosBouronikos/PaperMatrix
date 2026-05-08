# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import base64
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Tuple, Type, TypeVar

from pydantic import BaseModel, ValidationError

from .ollama_manager import OllamaManager
from .pdf_extractor import ExtractedPaperText
from .prompts import (
    FINAL_SYSTEM_PROMPT,
    FINAL_USER_PROMPT,
    JSON_REPAIR_SYSTEM_PROMPT,
    JSON_REPAIR_USER_PROMPT,
    METADATA_SYSTEM_PROMPT,
    METADATA_USER_PROMPT,
    SECTION_SYSTEM_PROMPT,
    SECTION_USER_PROMPT,
    VISION_TEXT_SYSTEM_PROMPT,
    VISION_TEXT_USER_PROMPT,
)
from .schemas import FinalSynthesis, MetadataExtraction, PaperRow, SectionSummary
from .utils import join_warnings, truncate_text

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class AnalysisError(RuntimeError):
    pass


@dataclass
class AnalysisResult:
    row: PaperRow
    warnings: List[str] = field(default_factory=list)


def extract_json_object(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = raw.find("{")
    if start < 0:
        raise ValueError("No JSON object found")
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(raw)):
        char = raw[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                candidate = raw[start : index + 1]
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
                break
    raise ValueError("Could not parse JSON object")


def validate_model(schema: Type[T], data: Dict[str, Any]) -> T:
    return schema.model_validate(data)


def chunk_text(name: str, text: str, max_chars: int = 10000) -> List[Tuple[str, str]]:
    text = (text or "").strip()
    if not text:
        return []
    chunks = []
    cursor = 0
    part = 1
    while cursor < len(text):
        chunk = text[cursor : cursor + max_chars]
        if cursor + max_chars < len(text):
            split_at = max(chunk.rfind("\n\n"), chunk.rfind(". "))
            if split_at > max_chars * 0.5:
                chunk = chunk[: split_at + 1]
        chunks.append((f"{name} part {part}" if len(text) > max_chars else name, chunk.strip()))
        cursor += len(chunk)
        part += 1
        if len(chunks) >= 12:
            break
    return chunks


class PaperAnalyzer:
    def __init__(self, ollama: OllamaManager, model_name: str, context_length: int = 16384):
        self.ollama = ollama
        self.model_name = model_name
        self.context_length = max(4096, int(context_length))

    def _char_budget(self, multiplier: float, minimum: int, maximum: int) -> int:
        return max(minimum, min(maximum, int(self.context_length * multiplier)))

    def analyze(self, extracted: ExtractedPaperText, summary_length: str = "Detailed") -> AnalysisResult:
        warnings = list(extracted.warnings)
        metadata = self._metadata(extracted, warnings)
        section_summaries = self._section_summaries(extracted, summary_length, warnings)
        final = self._final_synthesis(metadata, section_summaries, extracted.references_text, warnings)
        row = PaperRow(
            **final.model_dump(),
            abstract=extracted.abstract_text,
            pdf_filename=extracted.pdf_path.name,
            pdf_path=str(extracted.pdf_path),
            file_hash=extracted.file_hash,
            extraction_status="completed_with_warnings" if warnings else "completed",
        )
        combined_warnings = join_warnings([row.notes_or_warnings, *warnings])
        row.notes_or_warnings = combined_warnings
        return AnalysisResult(row=row, warnings=warnings)

    def image_page_to_text(self, page_number: int, png_bytes: bytes) -> str:
        image_b64 = base64.b64encode(png_bytes).decode("ascii")
        content = self.ollama.chat(
            self.model_name,
            [
                {"role": "system", "content": VISION_TEXT_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"{VISION_TEXT_USER_PROMPT}\nPage number: {page_number}",
                    "images": [image_b64],
                },
            ],
            response_format="json",
            context_length=self.context_length,
            timeout=180,
        )
        payload = extract_json_object(content)
        return str(payload.get("page_text", ""))

    def _metadata(self, extracted: ExtractedPaperText, warnings: List[str]) -> MetadataExtraction:
        text = "\n\n".join(
            part
            for part in [
                extracted.first_pages_text,
                extracted.abstract_text,
                extracted.methods_text[:2000],
            ]
            if part.strip()
        )
        user_prompt = METADATA_USER_PROMPT.replace(
            "<<<TEXT>>>",
            truncate_text(text, self._char_budget(2.0, 18000, 90000)),
        )
        return self._call_json(MetadataExtraction, METADATA_SYSTEM_PROMPT, user_prompt, warnings)

    def _section_summaries(
        self,
        extracted: ExtractedPaperText,
        summary_length: str,
        warnings: List[str],
    ) -> List[SectionSummary]:
        priority = [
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
        ]
        max_chunks = {"Concise": 5, "Standard": 8, "Detailed": 12}.get(summary_length, 12)
        section_chunk_chars = self._char_budget(2.2, 10000, 120000)
        chunks: List[Tuple[str, str]] = []
        grouped_sections = [
            ("Methods overview", extracted.methods_text),
            ("Results overview", extracted.results_text),
            ("Discussion overview", extracted.discussion_text),
        ]
        for name, text in grouped_sections:
            if text:
                chunks.extend(chunk_text(name, text, section_chunk_chars))
        for name in priority:
            if name in extracted.sections:
                chunks.extend(chunk_text(name, extracted.sections[name], section_chunk_chars))
            if len(chunks) >= max_chunks:
                break
        if not chunks:
            body = extracted.full_text.replace(extracted.references_text, "")
            chunks = chunk_text(
                "Full text excerpt",
                extracted.full_text_excerpted_or_chunked or truncate_text(body, self._char_budget(3.0, 50000, 180000)),
                section_chunk_chars,
            )

        summaries: List[SectionSummary] = []
        for name, text in chunks[:max_chunks]:
            user_prompt = SECTION_USER_PROMPT.replace(
                "<<<TEXT>>>",
                f"Section: {name}\n\n{truncate_text(text, self._char_budget(2.2, 14000, 120000))}",
            )
            try:
                summaries.append(self._call_json(SectionSummary, SECTION_SYSTEM_PROMPT, user_prompt, warnings))
            except Exception as exc:
                logger.exception("Section summary failed for %s", name)
                warnings.append(f"Section summary failed for {name}: {exc}")
        return summaries

    def _final_synthesis(
        self,
        metadata: MetadataExtraction,
        section_summaries: Iterable[SectionSummary],
        references_text: str,
        warnings: List[str],
    ) -> FinalSynthesis:
        metadata_json = json.dumps(metadata.model_dump(), ensure_ascii=False, indent=2)
        sections_json = json.dumps([item.model_dump() for item in section_summaries], ensure_ascii=False, indent=2)
        references = references_text or "References section not reliably detected."
        user_prompt = (
            FINAL_USER_PROMPT.replace("<<<METADATA_JSON>>>", metadata_json)
            .replace("<<<SECTION_SUMMARIES_JSON>>>", truncate_text(sections_json, self._char_budget(3.0, 50000, 180000)))
            .replace("<<<REFERENCES_TEXT>>>", truncate_text(references, self._char_budget(1.8, 25000, 120000)))
        )
        return self._call_json(FinalSynthesis, FINAL_SYSTEM_PROMPT, user_prompt, warnings)

    def _call_json(self, schema: Type[T], system_prompt: str, user_prompt: str, warnings: List[str]) -> T:
        content = self.ollama.chat(
            self.model_name,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format="json",
            context_length=self.context_length,
        )
        repaired = False
        try:
            payload = extract_json_object(content)
            return validate_model(schema, payload)
        except (ValueError, json.JSONDecodeError, ValidationError) as first_error:
            logger.warning("LLM JSON parse failed, attempting repair: %s", first_error)

        repair_prompt = JSON_REPAIR_USER_PROMPT.replace("<<<TEXT>>>", content)
        try:
            repaired_content = self.ollama.chat(
                self.model_name,
                [
                    {"role": "system", "content": JSON_REPAIR_SYSTEM_PROMPT},
                    {"role": "user", "content": repair_prompt},
                ],
                response_format="json",
                context_length=self.context_length,
            )
            payload = extract_json_object(repaired_content)
            repaired = True
            return validate_model(schema, payload)
        except Exception as exc:
            logger.exception("LLM JSON repair failed")
            raise AnalysisError(f"LLM returned invalid JSON: {exc}") from exc
        finally:
            if repaired:
                warnings.append("LLM output required repair")
