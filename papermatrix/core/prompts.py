# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

METADATA_SYSTEM_PROMPT = (
    "You are a rigorous academic research assistant. Extract only information "
    "supported by the provided paper text. Do not invent missing information. "
    "Return valid JSON only."
)

METADATA_USER_PROMPT = """Extract bibliographic metadata from the provided first pages and abstract. Return JSON with:
authors_apa_short, paper_title, year, doi, journal_or_source, keywords, notes_or_warnings.
APA 7 author rule:
1 author: Surname
2 authors: Surname & Surname
3 or more authors: Surname et al.
If unknown, write "Unknown author".
If a field is not found, write "Not detected" or leave DOI blank.
IMPORTANT: keywords must be a SINGLE STRING of comma-separated keywords, NOT a list. Example: "machine learning, neural networks, AI"
Text:
<<<TEXT>>>
"""

SECTION_SYSTEM_PROMPT = (
    "You are a rigorous academic research assistant. Extract only factual "
    "information supported by the text. Do not invent details. Return valid JSON only."
)

SECTION_USER_PROMPT = """Analyze this section of a research paper. Extract factual details useful for a research matrix.
Return JSON with:
section_name, research_problem, aim, methodology, participants, tools_or_instruments, data_analysis_methods, findings, limitations, important_citations_mentioned, warnings.
If something is not reported, write "Not reported in this section".
Section text:
<<<TEXT>>>
"""

FINAL_SYSTEM_PROMPT = (
    "You are a rigorous academic research assistant creating a literature-review "
    "matrix. You must synthesize only from the extracted paper evidence. Do not "
    "invent data. Return valid JSON only."
)

FINAL_USER_PROMPT = """Create the final spreadsheet row for this paper using the metadata, section summaries, and references below.

The detailed_paper_summary must be rich and useful. It must include:
- research problem
- aim
- methodology
- participants or dataset
- tools/instruments/software
- analysis approach
- main findings
- interpretation
- limitations
- relevance to future research

The important_references field must include 5 to 12 of the most important references from the reference list. Choose foundational, methodological, central, repeated, or highly relevant references. If the reference list is missing, say so.
IMPORTANT: important_references must be a SINGLE STRING (formatted as numbered list or bullet points), NOT a JSON list. Example: "1. Author et al. 2020...\n2. Another Author 2021..."

IMPORTANT: keywords must be a SINGLE STRING of comma-separated keywords, NOT a list. Example: "machine learning, neural networks, AI"

Return JSON matching this schema:
authors_apa_short, paper_title, year, doi, journal_or_source, methodology, participants, tools_or_instruments, data_analysis_methods, main_findings, detailed_paper_summary, important_references, keywords, notes_or_warnings.

Metadata:
<<<METADATA_JSON>>>

Section summaries:
<<<SECTION_SUMMARIES_JSON>>>

Reference list:
<<<REFERENCES_TEXT>>>
"""

JSON_REPAIR_SYSTEM_PROMPT = "Return valid JSON only. Do not add explanations."

JSON_REPAIR_USER_PROMPT = """Convert the following response into valid JSON matching the requested schema. Keep only information present in the response.
CRITICAL RULES:
- keywords must be a SINGLE STRING of comma-separated values, NOT a JSON list
- important_references must be a SINGLE STRING (numbered/bulleted list), NOT a JSON list
- important_citations_mentioned must be a SINGLE STRING (comma-separated), NOT a JSON list
- Convert any JSON lists to comma-separated strings in these fields

Response:
<<<TEXT>>>
"""

VISION_TEXT_SYSTEM_PROMPT = (
    "You are extracting text from a research-paper page image. Transcribe only "
    "visible text. Preserve headings when possible. Return JSON only."
)

VISION_TEXT_USER_PROMPT = (
    'Return JSON as {"page_text":"..."} with the visible text from this page image.'
)

DIRECT_EXTRACTION_SYSTEM_PROMPT = (
    "You are a rigorous academic research assistant. Extract only factual "
    "information from the paper text. Do not invent data. Return valid JSON only."
)

DIRECT_EXTRACTION_USER_PROMPT = """Analyze this research paper and extract all information needed for a literature-review spreadsheet row. Return a SINGLE JSON object.

APA 7 author citation format:
1 author: Surname
2 authors: Surname & Surname
3+ authors: Surname et al.

Return JSON with ALL these fields:
- authors_apa_short: APA short citation (e.g. "Smith et al.")
- paper_title: full title
- year: publication year
- doi: DOI string or ""
- journal_or_source: journal name
- methodology: research methodology used
- participants: sample/participants description
- tools_or_instruments: tools, instruments, software used
- data_analysis_methods: statistical/analytical methods
- main_findings: key results and findings
- detailed_paper_summary: comprehensive summary covering research problem, aim, methodology, participants, tools, analysis, findings, interpretation, limitations, and future research relevance
- important_references: 5-12 most important references as a numbered string (e.g. "1. Author 2020...\\n2. Author 2021...")
- keywords: comma-separated keywords as a single string

ALL fields must be strings. If not found, write "Not detected".

Paper text:
<<<TEXT>>>

Reference list:
<<<REFERENCES>>>
"""
