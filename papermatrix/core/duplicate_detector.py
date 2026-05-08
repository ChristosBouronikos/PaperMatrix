# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

try:
    from rapidfuzz import fuzz
except Exception:  # pragma: no cover - dependency is installed by requirements.
    fuzz = None


@dataclass
class DuplicateMatch:
    index: int
    reason: str
    score: float = 100.0
    existing_title: str = ""
    existing_doi: str = ""


def normalize_doi(doi: str) -> str:
    doi = (doi or "").strip().lower()
    doi = doi.replace("https://doi.org/", "").replace("http://doi.org/", "")
    doi = doi.replace("doi:", "").strip()
    return doi


def normalize_title(title: str) -> str:
    title = (title or "").lower()
    title = re.sub(r"[^a-z0-9\s]", " ", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title


def title_similarity(left: str, right: str) -> float:
    left_norm = normalize_title(left)
    right_norm = normalize_title(right)
    if not left_norm or not right_norm:
        return 0.0
    if fuzz is None:
        return 100.0 if left_norm == right_norm else 0.0
    return float(fuzz.token_set_ratio(left_norm, right_norm))


class DuplicateDetector:
    def __init__(self, existing_rows: Iterable[Dict[str, str]], title_threshold: float = 95.0):
        self.existing_rows: List[Dict[str, str]] = list(existing_rows)
        self.title_threshold = title_threshold

    def update_rows(self, rows: Iterable[Dict[str, str]]) -> None:
        self.existing_rows = list(rows)

    def find_duplicate(self, new_row: Dict[str, str]) -> Optional[DuplicateMatch]:
        new_doi = normalize_doi(new_row.get("doi", ""))
        new_title = new_row.get("paper_title", "")
        new_hash = (new_row.get("file_hash", "") or "").strip()

        for index, row in enumerate(self.existing_rows):
            existing_hash = (row.get("file_hash", "") or "").strip()
            if new_hash and existing_hash and new_hash == existing_hash:
                return DuplicateMatch(
                    index=index,
                    reason="file_hash",
                    existing_title=row.get("paper_title", ""),
                    existing_doi=row.get("doi", ""),
                )

        if new_doi:
            for index, row in enumerate(self.existing_rows):
                existing_doi = normalize_doi(row.get("doi", ""))
                if existing_doi and existing_doi == new_doi:
                    return DuplicateMatch(
                        index=index,
                        reason="doi",
                        existing_title=row.get("paper_title", ""),
                        existing_doi=row.get("doi", ""),
                    )

        best_match: Optional[DuplicateMatch] = None
        for index, row in enumerate(self.existing_rows):
            score = title_similarity(new_title, row.get("paper_title", ""))
            if score >= self.title_threshold and (best_match is None or score > best_match.score):
                best_match = DuplicateMatch(
                    index=index,
                    reason="title",
                    score=score,
                    existing_title=row.get("paper_title", ""),
                    existing_doi=row.get("doi", ""),
                )
        return best_match

    @staticmethod
    def resolve_action(behavior: str, duplicate: Optional[DuplicateMatch], ask_replace_decision: bool = False) -> str:
        if duplicate is None:
            return "add"
        if behavior == "Update existing row if duplicate found":
            return "update"
        if behavior == "Ask before replacing duplicate":
            return "update" if ask_replace_decision else "skip"
        return "skip"
