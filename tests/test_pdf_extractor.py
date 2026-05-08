# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from papermatrix.core.pdf_extractor import detect_sections, extract_section_group


def test_detect_sections_case_insensitive_common_headings():
    text = """
ABSTRACT
Summary text.

1 Introduction
Problem text.

Methods
Method text.

Results
Result text.

Discussion
Discussion text.
"""
    sections = detect_sections(text)
    assert sections["Abstract"] == "Summary text."
    assert sections["Introduction"] == "Problem text."
    assert sections["Methods"] == "Method text."
    assert sections["Results"] == "Result text."
    assert sections["Discussion"] == "Discussion text."


def test_extract_section_group_combines_required_structured_fields():
    sections = {
        "Methods": "Method text.",
        "Participants": "N = 10.",
        "Data Analysis": "ANOVA.",
    }
    grouped = extract_section_group(sections, ["Methods", "Participants", "Data Analysis"])
    assert "Method text." in grouped
    assert "N = 10." in grouped
    assert "ANOVA." in grouped
