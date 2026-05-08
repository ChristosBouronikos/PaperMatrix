# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import re
from dataclasses import dataclass


REFERENCE_HEADING_RE = re.compile(
    r"(?im)^\s*(references|bibliography|works cited|literature cited)\s*$"
)

APPENDIX_HEADING_RE = re.compile(r"(?im)^\s*(appendix|appendices|supplementary materials?)\b.*$")


@dataclass
class ReferenceExtraction:
    references_text: str
    warning: str = ""


def clean_reference_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"-\n(?=[a-z])", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    lines = [line.strip() for line in text.splitlines()]
    cleaned_lines = []
    for line in lines:
        if not line:
            if cleaned_lines and cleaned_lines[-1]:
                cleaned_lines.append("")
            continue
        if re.match(r"^(\[\d+\]|\d+\.|[A-Z][A-Za-z'`-]+,\s+[A-Z])", line) and cleaned_lines:
            if cleaned_lines[-1]:
                cleaned_lines.append("")
        cleaned_lines.append(line)
    cleaned = "\n".join(cleaned_lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def extract_references(full_text: str) -> ReferenceExtraction:
    matches = list(REFERENCE_HEADING_RE.finditer(full_text or ""))
    if not matches:
        return ReferenceExtraction("", "References section not detected")

    start = matches[-1].end()
    tail = full_text[start:]
    appendix_match = APPENDIX_HEADING_RE.search(tail)
    if appendix_match:
        tail = tail[: appendix_match.start()]

    cleaned = clean_reference_text(tail)
    if len(cleaned) < 40:
        return ReferenceExtraction(cleaned, "References section not reliably detected")
    return ReferenceExtraction(cleaned)
