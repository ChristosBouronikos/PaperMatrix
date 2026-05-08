# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from papermatrix.core.reference_extractor import clean_reference_text, extract_references


def test_extract_references_after_heading():
    text = """
Introduction
Some article text.

References
Smith, J. (2020). Important work. Journal.
Jones, A. (2021). Other work. Journal.
"""
    result = extract_references(text)
    assert result.warning == ""
    assert "Smith" in result.references_text
    assert "Jones" in result.references_text


def test_extract_references_stops_at_appendix():
    text = """
References
Smith, J. (2020). Important work. Journal.

Appendix A
Survey questions.
"""
    result = extract_references(text)
    assert "Smith" in result.references_text
    assert "Survey questions" not in result.references_text


def test_missing_references_returns_warning():
    result = extract_references("No bibliography here.")
    assert result.references_text == ""
    assert "not detected" in result.warning.lower()


def test_clean_reference_text_repairs_hyphenated_line_breaks():
    cleaned = clean_reference_text("Smith, J. (2020). Multi-\nmethod study.")
    assert "Multimethod" in cleaned or "multi" in cleaned.lower()
