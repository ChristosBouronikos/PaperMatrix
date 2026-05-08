from typing import Any, Dict
from papermatrix.core.schemas import SectionSummary
from papermatrix.core.paper_analyzer import validate_model

data = {
    "section_name": "Methods",
    "tools_or_instruments": ["Data Lab", "TAP", "SIA"],
    "data_analysis_methods": ["SQL/ADQL query capabili", "image cutouts"],
    "methodology": ["Method 1", "Method 2"] # this wasn't in string_fields
}

res = validate_model(SectionSummary, data)
print("Success:", res)
