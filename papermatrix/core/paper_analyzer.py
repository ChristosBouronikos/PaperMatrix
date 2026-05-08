# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Tuple, Type, TypeVar

from pydantic import BaseModel, ValidationError

from .ollama_manager import OllamaManager
from .pdf_extractor import ExtractedPaperText
from .prompts import (
    DIRECT_EXTRACTION_SYSTEM_PROMPT,
    DIRECT_EXTRACTION_USER_PROMPT,
    FINAL_SYSTEM_PROMPT,
    FINAL_USER_PROMPT,
    JSON_REPAIR_SYSTEM_PROMPT,
    JSON_REPAIR_USER_PROMPT,
    METADATA_SYSTEM_PROMPT,
    METADATA_USER_PROMPT,
    SECTION_SYSTEM_PROMPT,
    SECTION_USER_PROMPT,
)
from .schemas import FinalSynthesis, MetadataExtraction, PaperRow, SectionSummary
from .utils import join_warnings, truncate_text

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
ANALYSIS_TIMEOUT_SECONDS = 180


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


def normalize_json_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize LLM output to match schema expectations.
    
    - Convert list fields to comma-separated strings (e.g., keywords)
    - Handle common LLM mistakes
    """
    normalized = data.copy()
    
    # Fields that should be strings but might be returned as lists
    string_fields = ["keywords", "important_references", "notes_or_warnings", "important_citations_mentioned", "warnings", "tools_or_instruments", "data_analysis_methods"]
    
    for field in string_fields:
        if field in normalized and isinstance(normalized[field], list):
            # Convert list to comma-separated string
            normalized[field] = ", ".join(str(item).strip() for item in normalized[field] if item)
            if not normalized[field]:
                # If empty after joining, set to empty string
                normalized[field] = ""
            logger.debug(f"Converted {field} from list to string: {normalized[field][:100]}")
    
    return normalized


def validate_model(schema: Type[T], data: Dict[str, Any]) -> T:
    normalized = normalize_json_data(data)
    return schema.model_validate(normalized)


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
    def __init__(
        self,
        ollama: OllamaManager,
        model_name: str,
        context_length: int = 16384,
        request_timeout: int = ANALYSIS_TIMEOUT_SECONDS,
    ):
        self.ollama = ollama
        self.model_name = model_name
        self.context_length = max(4096, int(context_length))
        self.request_timeout = max(120, int(request_timeout))

    def _char_budget(self, multiplier: float, minimum: int, maximum: int) -> int:
        return max(minimum, min(maximum, int(self.context_length * multiplier)))

    def analyze(self, extracted: ExtractedPaperText, summary_length: str = "Detailed") -> AnalysisResult:
        warnings = list(extracted.warnings)

        # Fast path: single LLM call for everything
        try:
            final = self._direct_extraction(extracted, warnings)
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
        except Exception as exc:
            logger.warning("Direct extraction failed, falling back to multi-step: %s", exc)
            warnings.append("Direct extraction failed, used multi-step fallback.")

        # Fallback: 3-step pipeline (metadata → sections → synthesis)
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

    def _direct_extraction(self, extracted: ExtractedPaperText, warnings: List[str]) -> FinalSynthesis:
        """Single-pass extraction: 1 LLM call instead of 3."""
        # Build a focused text excerpt from the paper
        parts = []
        if extracted.first_pages_text:
            parts.append(extracted.first_pages_text)
        if extracted.abstract_text:
            parts.append(f"ABSTRACT:\n{extracted.abstract_text}")
        if extracted.methods_text:
            parts.append(f"METHODS:\n{truncate_text(extracted.methods_text, 4000)}")
        if extracted.results_text:
            parts.append(f"RESULTS:\n{truncate_text(extracted.results_text, 3000)}")
        if extracted.discussion_text:
            parts.append(f"DISCUSSION:\n{truncate_text(extracted.discussion_text, 3000)}")
        if not parts:
            # No sections detected, use full text excerpt
            body = extracted.full_text.replace(extracted.references_text, "")
            parts.append(truncate_text(body, 12000))

        paper_text = truncate_text("\n\n".join(parts), self._char_budget(1.5, 8000, 24000))
        references = truncate_text(
            extracted.references_text or "References section not detected.",
            self._char_budget(0.8, 4000, 12000),
        )

        user_prompt = (
            DIRECT_EXTRACTION_USER_PROMPT
            .replace("<<<TEXT>>>", paper_text)
            .replace("<<<REFERENCES>>>", references)
        )
        return self._call_json(FinalSynthesis, DIRECT_EXTRACTION_SYSTEM_PROMPT, user_prompt, warnings)


    def _metadata(self, extracted: ExtractedPaperText, warnings: List[str]) -> MetadataExtraction:
        text = "\n\n".join(
            part
            for part in [
                extracted.first_pages_text,
                extracted.abstract_text,
                extracted.methods_text[:1000],
            ]
            if part.strip()
        )
        user_prompt = METADATA_USER_PROMPT.replace(
            "<<<TEXT>>>",
            truncate_text(text, self._char_budget(1.5, 8000, 30000)),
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
            "Methods",
            "Methodology",
            "Materials and Methods",
            "Results",
            "Findings",
            "Discussion",
            "Conclusion",
        ]
        max_chunks = {"Concise": 3, "Standard": 4, "Detailed": 6}.get(summary_length, 6)
        section_chunk_chars = self._char_budget(1.5, 6000, 40000)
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
                extracted.full_text_excerpted_or_chunked or truncate_text(body, self._char_budget(2.0, 20000, 60000)),
                section_chunk_chars,
            )

        selected = chunks[:max_chunks]

        # Combine all sections into a single prompt to minimize LLM calls
        combined_text_parts = []
        for name, text in selected:
            truncated = truncate_text(text, self._char_budget(1.5, 4000, 30000))
            combined_text_parts.append(f"=== SECTION: {name} ===\n{truncated}")
        combined_text = "\n\n".join(combined_text_parts)

        combined_prompt = SECTION_USER_PROMPT.replace(
            "<<<TEXT>>>",
            f"Multiple sections follow. Return a JSON array of objects, one per section.\n\n{combined_text}",
        )

        try:
            content = self.ollama.chat(
                self.model_name,
                [
                    {"role": "system", "content": SECTION_SYSTEM_PROMPT},
                    {"role": "user", "content": combined_prompt},
                ],
                response_format="json",
                context_length=self.context_length,
                timeout=self.request_timeout,
            )
            return self._parse_section_summaries(content, warnings)
        except Exception as exc:
            logger.warning("Combined section summary failed, falling back to individual calls: %s", exc)

        # Fallback: individual calls (slower but more robust)
        summaries: List[SectionSummary] = []
        for name, text in selected:
            user_prompt = SECTION_USER_PROMPT.replace(
                "<<<TEXT>>>",
                f"Section: {name}\n\n{truncate_text(text, self._char_budget(1.5, 4000, 30000))}",
            )
            try:
                summaries.append(self._call_json(SectionSummary, SECTION_SYSTEM_PROMPT, user_prompt, warnings))
            except Exception as exc:
                logger.exception("Section summary failed for %s", name)
                warnings.append(f"Section summary failed for {name}: {exc}")
        return summaries

    def _parse_section_summaries(self, content: str, warnings: List[str]) -> List[SectionSummary]:
        """Parse combined section summaries from a single LLM response."""
        raw = (content or "").strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I)
        raw = re.sub(r"\s*```$", "", raw)

        summaries: List[SectionSummary] = []

        # Try parsing as a JSON array first
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        summaries.append(validate_model(SectionSummary, item))
                if summaries:
                    return summaries
            elif isinstance(parsed, dict):
                # LLM returned a single object instead of an array
                # Check if it wraps an array (e.g. {"sections": [...]})
                for value in parsed.values():
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict):
                                summaries.append(validate_model(SectionSummary, item))
                        if summaries:
                            return summaries
                # It's a single section summary
                summaries.append(validate_model(SectionSummary, parsed))
                return summaries
        except (json.JSONDecodeError, ValidationError):
            pass

        # Try extracting a JSON array manually
        arr_start = raw.find("[")
        if arr_start >= 0:
            depth = 0
            in_string = False
            escape = False
            for index in range(arr_start, len(raw)):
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
                elif char == "[":
                    depth += 1
                elif char == "]":
                    depth -= 1
                    if depth == 0:
                        try:
                            arr = json.loads(raw[arr_start : index + 1])
                            for item in arr:
                                if isinstance(item, dict):
                                    summaries.append(validate_model(SectionSummary, item))
                            if summaries:
                                return summaries
                        except (json.JSONDecodeError, ValidationError):
                            pass
                        break

        # Last resort: try to find individual JSON objects
        try:
            payload = extract_json_object(content)
            summaries.append(validate_model(SectionSummary, payload))
            return summaries
        except Exception:
            pass

        raise ValueError("Could not parse combined section summaries")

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
            .replace("<<<SECTION_SUMMARIES_JSON>>>", truncate_text(sections_json, self._char_budget(2.0, 20000, 60000)))
            .replace("<<<REFERENCES_TEXT>>>", truncate_text(references, self._char_budget(1.0, 8000, 30000)))
        )
        return self._call_json(FinalSynthesis, FINAL_SYSTEM_PROMPT, user_prompt, warnings)

    def _call_json(self, schema: Type[T], system_prompt: str, user_prompt: str, warnings: List[str]) -> T:
        try:
            content = self.ollama.chat(
                self.model_name,
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format="json",
                context_length=self.context_length,
                timeout=self.request_timeout,
            )
        except RuntimeError as e:
            logger.exception("Ollama server error during chat")
            raise AnalysisError(f"Ollama server error: {e}") from e
        except Exception as e:
            logger.exception("Unexpected error during chat")
            raise AnalysisError(f"LLM communication failed: {e}") from e
        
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
                timeout=self.request_timeout,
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
