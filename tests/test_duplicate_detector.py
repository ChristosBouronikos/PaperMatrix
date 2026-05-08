# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

import pytest

pytest.importorskip("rapidfuzz")

from papermatrix.core.duplicate_detector import DuplicateDetector, normalize_doi, normalize_title, title_similarity


def test_normalize_title_removes_punctuation_and_case():
    assert normalize_title("A Study: Of Vision-Based Learning!") == "a study of vision based learning"


def test_normalize_doi_strips_url_and_prefix():
    assert normalize_doi("https://doi.org/10.1000/XYZ") == "10.1000/xyz"
    assert normalize_doi("doi:10.1000/XYZ") == "10.1000/xyz"


def test_detects_duplicate_by_doi():
    detector = DuplicateDetector([{"doi": "10.123/test", "paper_title": "Old"}])
    match = detector.find_duplicate({"doi": "https://doi.org/10.123/test", "paper_title": "New"})
    assert match is not None
    assert match.reason == "doi"


def test_detects_duplicate_by_file_hash():
    detector = DuplicateDetector([{"file_hash": "abc", "paper_title": "Old"}])
    match = detector.find_duplicate({"file_hash": "abc", "paper_title": "New"})
    assert match is not None
    assert match.reason == "file_hash"


def test_detects_duplicate_by_title_similarity():
    detector = DuplicateDetector([{"paper_title": "The Effect of Tactile Maps on Spatial Learning"}])
    match = detector.find_duplicate({"paper_title": "Effect of Tactile Maps on Spatial Learning"})
    assert match is not None
    assert match.reason == "title"
    assert title_similarity("Effect of Tactile Maps", "The Effect of Tactile Maps") >= 95


def test_duplicate_action_resolution():
    detector = DuplicateDetector([{"paper_title": "Same Paper"}])
    match = detector.find_duplicate({"paper_title": "Same Paper"})
    assert DuplicateDetector.resolve_action("Skip duplicates", match) == "skip"
    assert DuplicateDetector.resolve_action("Update existing row if duplicate found", match) == "update"
    assert DuplicateDetector.resolve_action("Ask before replacing duplicate", match, ask_replace_decision=True) == "update"
